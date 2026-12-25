"""Closed rule catalogue for step 6 of the large-data flow (feature 013).

Key, text and number cleaning extend the original three operations.  This module holds the pure rule logic — parameter
validation, proposal construction (a date rule from a finding's
``dateEvidence``, a replace map from the pass-A value counts kept by Q1),
the per-cell apply functions that the later write pass reuses, and the
bounded ``preview`` computed over the retained value counts.  Nothing here
touches HTTP, the session or the filesystem.
"""
from __future__ import annotations

import re
from collections import Counter
from copy import deepcopy
from pbip_assistant.sources.stream.normalise import canonical_ops, clean_text, text_clean_kinds
from datetime import date, datetime

from pbip_assistant.errors import InputError
from pbip_assistant.sources.assistant_cells import cell_kind, date_text_parts
from pbip_assistant.sources.assistant_ingest import _cell_text, canonical_hash
from pbip_assistant.sources.stream.notices import spelling_key
from pbip_assistant.sources.stream.profile import hash64, normalise_key


RULE_KINDS = ("date_normalise", "replace_values", "lookup_column",
              "key_normalise", "number_normalise", "text_clean")
DATE_ORDERS = ("dmy", "mdy")
DATE_TARGETS = ("date", "text_iso", "text_dmy")
MAX_REPLACE_PAIRS = 500
MAX_RULE_VALUE_CHARS = 255
LOOKUP_MAX_ROWS = 100_000

_RULE_NAMES = {
    "number_normalise": "Chuẩn hoá số {column}",
    "text_clean": "Làm sạch chữ {column}",
    "key_normalise": "Chuẩn hoá khoá {column}",
    "date_normalise": "Đưa cột {column} về một dạng",
    "replace_values": "Gộp các cách viết của {column}",
    "lookup_column": "Tra cứu {columns} cho {table}",
}


def rule_invalid(detail: str) -> None:
    raise InputError("LD_RULE_INVALID", "large", detail)


# --- validation -------------------------------------------------------------


def validate_params(kind: str, params: dict, counts: dict | None = None) -> None:
    """Shape-check ``params`` for ``kind``; ``counts`` limits map keys."""
    if not isinstance(params, dict):
        rule_invalid("Rule parameters must be an object")
    if kind in ("key_normalise", "number_normalise", "text_clean"):
        if not isinstance(params.get("column"), str) or not params["column"]:
            rule_invalid("Missing column")
        if kind == "key_normalise":
            canonical_ops(params.get("ops"))
            if set(params) != {"column", "ops"}:
                rule_invalid("Invalid key parameters")
        elif kind == "text_clean":
            if set(params) != {"column"}:
                rule_invalid("Unexpected text options")
        else:
            if set(params) - {"column", "thousands", "decimal", "separatorSource", "unitColumn"}:
                rule_invalid("Invalid number options")
            validate_style(params.get("thousands"), params.get("decimal"))
            if params.get("separatorSource") not in ("column", "set", "evidence"):
                rule_invalid("Invalid separator source")
            if not isinstance(params.get("unitColumn", False), bool):
                rule_invalid("unitColumn must be boolean")
        return
    if kind == "date_normalise":
        if set(params) - {"column", "order", "target"}:
            rule_invalid("Unknown date_normalise parameter")
        if params.get("order") not in (*DATE_ORDERS, None):
            rule_invalid("order must be dmy, mdy or null")
        if params.get("target") not in (*DATE_TARGETS, None):
            rule_invalid("target must be date, text_iso, text_dmy or null")
        return
    if kind == "replace_values":
        if set(params) - {"column", "map"}:
            rule_invalid("Unknown replace_values parameter")
        mapping = params.get("map")
        if not isinstance(mapping, dict) or len(mapping) > MAX_REPLACE_PAIRS:
            rule_invalid("map must be an object of at most 500 pairs")
        for key, target in mapping.items():
            if (not isinstance(key, str) or not isinstance(target, str)
                    or not 1 <= len(target) <= MAX_RULE_VALUE_CHARS):
                rule_invalid("Map entries must be strings of 1-255 characters")
            if counts is not None and key not in counts:
                rule_invalid("A map key is not a value of the column")
        return
    if kind == "lookup_column":
        if set(params) - {"keys", "from", "columns", "lookup"}:
            rule_invalid("Unknown lookup_column parameter")
        keys = params.get("keys")
        if (not isinstance(keys, list) or not 1 <= len(keys) <= 2
                or not all(isinstance(key, str) and key for key in keys)):
            rule_invalid("keys must be one or two column names")
        columns = params.get("columns")
        if (not isinstance(columns, list) or not columns
                or not all(isinstance(name, str) and name for name in columns)):
            rule_invalid("columns must name at least one new column")
        lookup = params.get("lookup")
        if lookup is not None and not isinstance(lookup, dict):
            rule_invalid("An embedded lookup must be an object")
        return
    rule_invalid("Unknown rule kind")


def needs_of(rule: dict) -> list:
    """Parameters still missing before the rule may be approved."""
    kind, params = rule.get("kind"), rule.get("params") or {}
    if kind == "number_normalise":
        return [] if params.get("decimal") else ["separators"]
    if kind in ("text_clean", "key_normalise"):
        return []
    if kind == "date_normalise":
        shapes = (rule.get("evidence") or {}).get("shapes") or []
        dated = any(entry.get("shape") != "YYYY-MM-DD" for entry in shapes)
        needs = []
        if dated and params.get("order") is None:
            needs.append("order")
        if params.get("target") is None:
            needs.append("target")
        return needs
    if kind == "replace_values":
        return [] if isinstance(params.get("map"), dict) else ["map"]
    if kind == "lookup_column":
        needs = [key for key in ("keys", "columns") if not params.get(key)]
        if not params.get("from") and params.get("lookup") is None:
            needs.append("from")
        return needs
    return []


# --- proposals --------------------------------------------------------------


def propose_date(column: str, evidence: dict | None) -> tuple[dict, list, dict]:
    """(params, needs, evidence) for a date rule from a finding's
    ``dateEvidence`` — shapes per the contract, order only when proven."""
    evidence = evidence or {}
    shapes = []
    if evidence.get("iso"):
        shapes.append({"shape": "YYYY-MM-DD", "rows": evidence["iso"]})
    needs_order = False
    proven: list[tuple[str, int]] = []
    for shape in evidence.get("shapes") or []:
        rows = shape["dayFirst"] + shape["monthFirst"] + shape["ambiguous"]
        separator = shape["separator"]
        order = shape.get("order")
        if order in ("DMY", "MDY"):
            low = order.lower()
            name = (f"{'DD' if low == 'dmy' else 'MM'}{separator}"
                    f"{'MM' if low == 'dmy' else 'DD'}{separator}YYYY")
            shapes.append({"shape": name, "rows": rows, "order": low, "proven": True})
            proven.append((low, rows))
        else:
            shapes.append({"shape": f"NN{separator}NN{separator}YYYY",
                           "rows": rows, "proven": False})
            needs_order = True
    needs = ["order"] if needs_order else []
    order = max(proven, key=lambda item: item[1])[0] \
        if proven and not needs_order else None
    needs.append("target")
    return {"column": column, "order": order, "target": None}, needs, \
        {"shapes": shapes}


def propose_replace_map(counts: dict) -> dict:
    """Proposed value map: minority spellings → the most frequent spelling."""
    groups: dict[str, dict[str, int]] = {}
    for value, rows in counts.items():
        groups.setdefault(spelling_key(value), {})[value] = rows
    mapping = {}
    for forms in groups.values():
        if len(forms) < 2:
            continue
        majority = min(forms.items(), key=lambda item: (-item[1], item[0]))[0]
        for value in forms:
            if value != majority:
                mapping[value] = majority
    return mapping


def new_rule(rule_id: str, order: int, table: str, kind: str, params: dict,
             origin: str, evidence: dict | None, counts: dict | None) -> dict:
    """A proposed rule dict; ``needs`` and ``preview`` are derived."""
    rule = {"ruleId": rule_id, "order": order,
            "name": _RULE_NAMES[kind].format(
                column=params.get("column") or (params.get("keys") or [""])[0],
                columns=", ".join(params.get("columns") or []),
                table=table),
            "table": table, "kind": kind, "params": params, "origin": origin,
            "state": "proposed", "evidence": evidence}
    rule["needs"] = needs_of(rule)
    rule["preview"] = preview(rule, counts)
    return rule


# --- apply + preview --------------------------------------------------------


def validate_style(thousands, decimal):
    if thousands not in (".", ",", " ", "") or decimal not in (".", ",") or decimal == thousands:
        rule_invalid("Choose distinct thousands and decimal separators")


_PREFIX = re.compile(r"^(?:([đ₫$€£¥]) ?|([^\W\d_]{1,10}) )")
_SUFFIX = re.compile(r" ?([đ₫$€£¥]|[^\W\d_]{1,10}[0-9]{0,9})$")


def apply_number(cell, params):
    """Return canonical decimal, changed, unhandled, original unit. Never use float."""
    value = cell.strip()
    if not value:
        return "", False, False, ""
    invalid = (cell, False, True, "")
    if "%" in value:
        return invalid
    unit = ""
    prefix = _PREFIX.match(value)
    if prefix:
        unit = prefix.group(1) or prefix.group(2)
        value = value[prefix.end():]
    else:
        suffix = _SUFFIX.search(value)
        if suffix:
            unit = suffix.group(1)
            if len(unit) > 10:
                return invalid
            value = value[:suffix.start()]
    negative = value.startswith("-") or (value.startswith("(") and value.endswith(")"))
    if negative:
        value = value[1:] if value.startswith("-") else value[1:-1]
    sep = params["thousands"]
    integer, mark, fraction = value.partition(params["decimal"])
    if mark and not (fraction.isascii() and fraction.isdigit()):
        return invalid
    if sep and sep in integer:
        parts = integer.split(sep)
        if not 1 <= len(parts[0]) <= 3 or any(len(part) != 3 for part in parts[1:]):
            return invalid
        integer = "".join(parts)
    if not integer.isascii() or not integer.isdigit():
        return invalid
    fraction = fraction.rstrip("0")
    result = (integer.lstrip("0") or "0") + ("." + fraction if fraction else "")
    if negative and result != "0":
        result = "-" + result
    return result, result != cell, False, unit


def unit_summary(counts):
    forms = {}
    for unit, count in counts.items():
        forms.setdefault(unit.casefold(), Counter())[unit] += count
    rows = [{"unit": min(group, key=lambda u: (-group[u], u)), "cells": sum(group.values())}
            for group in forms.values()]
    rows.sort(key=lambda item: (-item["cells"], item["unit"]))
    if len(rows) > 50:
        rows[50:] = [{"unit": "khác", "cells": sum(i["cells"] for i in rows[50:])}]
    return {"strippedUnits": rows, "mixedUnits": len(forms) > 1}


def _visible(text):
    return "".join("·" if c == " " else "⇥" if c == "\t" else
                   c if c.isprintable() else f"⟨U+{ord(c):04X}⟩" for c in text)


def clean_preview(kind, params, counts):
    changed = missed = 0
    examples = []
    units = Counter()
    kinds = dict.fromkeys(("innerSpace", "specialSpace", "control"), 0)
    for value, n in counts.items():
        if kind == "number_normalise":
            out, different, bad, unit = apply_number(value, params)
            missed += n if bad else 0
            if unit:
                units[unit] += n
        else:
            out = clean_text(value)
            different = out != value
            for key, flag in zip(kinds, text_clean_kinds(value) or ()):
                if flag:
                    kinds[key] += n
        if different:
            changed += n
            if len(examples) < 3:
                show = _visible if kind == "text_clean" else str
                examples.append({"from": show(value), "to": show(out)})
    result = {"rowsChanged": changed, "rowsUnhandled": missed, "examples": examples}
    if kind == "text_clean":
        result["byKind"] = kinds
    else:
        result.update(unit_summary(units))
        if units:
            params.setdefault("unitColumn", result["mixedUnits"])
        elif params.get("unitColumn"):
            rule_invalid("No unit found")
        else:
            params.pop("unitColumn", None)
        if params.get("unitColumn"):
            result["unitColumn"] = params["column"] + "_don_vi"
    return result


def apply_date(cell: str, params: dict) -> tuple:
    """(new_value, changed, unhandled, empty) for one ``date_normalise``
    cell.  An empty cell is neither changed nor unhandled (LD-D33/E3); an
    ISO date-time cell rewrites to its date part and counts as changed."""
    value = cell.strip() if isinstance(cell, str) else cell
    if not isinstance(value, str) or not value:
        return cell, False, False, True
    kind = cell_kind(value)
    parsed = None
    if kind == "date":
        try:
            parsed = date.fromisoformat(value)
        except ValueError:
            return value, False, True, False
    elif kind == "datetime":
        try:
            parsed = datetime.fromisoformat(value.replace(" ", "T", 1)).date()
        except ValueError:
            return value, False, True, False
    else:
        parts = date_text_parts(value)
        if parts is None:
            return value, False, True, False
        separator, first, second = parts
        order = params.get("order")
        if order == "mdy":
            day, month = second, first
        elif order == "dmy":
            day, month = first, second
        elif first > 12:
            day, month = first, second
        elif second > 12:
            day, month = second, first
        else:
            return value, False, True, False
        try:
            parsed = date(int(value.split(separator)[2][:4]), month, day)
        except (ValueError, IndexError):
            return value, False, True, False
    if params.get("target") == "text_dmy":
        text = f"{parsed.day:02d}/{parsed.month:02d}/{parsed.year:04d}"
    else:
        text = parsed.isoformat()
    return text, text != value, False, False


def apply_replace(cell: str, params: dict) -> tuple:
    """(new_value, changed, unhandled) for one ``replace_values`` cell."""
    value = cell.strip() if isinstance(cell, str) else cell
    mapping = params.get("map") or {}
    if isinstance(value, str) and value in mapping:
        return mapping[value], mapping[value] != value, False
    return cell, False, False


def apply_lookup(key_values: tuple, lookup: dict, width: int) -> tuple:
    """(new_cells, unhandled) — a missed key yields empty new columns."""
    found = lookup.get(key_values)
    if found is None:
        return [""] * width, True
    return list(found), False


def preview(rule: dict, counts: dict | None) -> dict:
    """``{"rowsChanged", "examples"}`` over the retained value counts."""
    if rule.get("needs"):
        return {"rowsChanged": None, "examples": []}
    kind = rule.get("kind")
    if kind in ("lookup_column", "key_normalise"):
        return {"rowsChanged": None, "examples": []}
    if counts is None:
        # A date column over the retained-value cap still gets a bound
        # from its evidence (per the plan note); replace rules never reach
        # here because proposing them requires the counts.
        if kind == "date_normalise":
            shapes = (rule.get("evidence") or {}).get("shapes") or []
            return {"rowsChanged": sum(entry["rows"] for entry in shapes
                                       if entry.get("shape") != "YYYY-MM-DD"),
                    "examples": []}
        return {"rowsChanged": None, "examples": []}
    if kind in ("number_normalise", "text_clean"):
        return clean_preview(kind, rule["params"], counts)
    apply = apply_date if kind == "date_normalise" else apply_replace
    changed = 0
    examples = []
    for value, rows in sorted(counts.items()):
        new, flag, *_rest = apply(value, rule.get("params") or {})
        if flag:
            changed += rows
            if len(examples) < 3:
                examples.append({"before": value, "after": new})
    return {"rowsChanged": changed, "examples": examples}


# --- lookup table check (T114) ----------------------------------------------


def check_lookup_unique(path, reading, keys: list,
                        limit: int = LOOKUP_MAX_ROWS) -> int:
    """Stream the lookup table once; returns its data-row count.

    ``LD_LOOKUP_TOO_LARGE`` past ``limit`` rows, ``LD_LOOKUP_NOT_UNIQUE`` on
    the second occurrence of a (normalised) key combination.
    """
    from pbip_assistant.sources.stream.reader import iter_rows

    stream = iter_rows(path, reading)
    try:
        first = next(stream, None)
        header = [_cell_text(cell).strip() for cell in first] if first else []
        try:
            indexes = [header.index(key) for key in keys]
        except ValueError:
            rule_invalid("A lookup key is not a column of the from table")
        seen = set()
        rows = 0
        for row in stream:
            values = [_cell_text(cell).strip() for cell in row]
            key = hash64("\x00".join(normalise_key(values[index])
                                   if index < len(values) else ""
                                   for index in indexes))
            if key in seen:
                raise InputError("LD_LOOKUP_NOT_UNIQUE", "large",
                                 "The lookup keys do not identify one row")
            seen.add(key)
            rows += 1
            if rows > limit:
                raise InputError("LD_LOOKUP_TOO_LARGE", "large",
                                 "The lookup table exceeds 100000 rows")
    finally:
        stream.close()
    return rows


# --- hashing -----------------------------------------------------------------


def rules_hash(rules: list, duplicates: dict, card_decisions: dict,
               key_rules: list | None = None) -> str:
    """Fingerprint of the approved rules in order plus both decisions.

    Approved step-4b key rules (feature 017) join the fingerprint only when
    present, so a scan without key rules keeps its 013 hash.
    """
    approved = [{"order": rule["order"], "kind": rule["kind"],
                 "table": rule["table"], "params": deepcopy(rule["params"])}
                for rule in sorted(rules, key=lambda item: item["order"])
                if rule.get("state") == "approved"]
    document = {
        "rules": approved,
        "duplicates": sorted((table_id, entry.get("choice"))
                             for table_id, entry in duplicates.items()),
        "cards": sorted(card_decisions.items())}
    keys = sorted(([rule["params"]["column"], list(rule["params"]["ops"])]
                   for rule in key_rules or () if rule.get("state") == "approved"))
    if keys:
        document["keyRules"] = keys
    return canonical_hash(document)
