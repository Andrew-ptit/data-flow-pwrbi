"""AI value grouping for step 6 (feature 013, T115).

The disclosure package is the ONLY payload the grouping responder ever
sees: ``{"column", "distinct", "values": [{value, rows}]}`` — no counts of
other columns, no library, no examples, no findings.  Values are ordered
by descending row count, then by the value itself, so the package is
deterministic for the same data.

``check_response`` validates the responder's answer: every known value in
exactly one group, unknown values dropped, omitted values marked
``unassigned``, group names 1-100 characters.  Nothing here touches HTTP
or the filesystem.
"""
from __future__ import annotations

from pbip_assistant.errors import InputError


GROUPING_LIMIT = 200
MAX_GROUP_NAME_CHARS = 100


def grouping_too_many() -> None:
    raise InputError("LD_GROUPING_TOO_MANY", "large",
                     "The column has more than 200 distinct values")


def _invalid_response(detail: str) -> None:
    raise InputError("CODEX_RESPONSE_INVALID", "codex", detail)


def local_counts(counts):
    """Retain the most frequent original spelling, using lexical ties."""
    from pbip_assistant.sources.stream.notices import spelling_key
    winners, representatives, totals = {}, {}, {}
    for value in sorted(counts, key=lambda v: (-counts[v], v)):
        rep = winners.setdefault(spelling_key(value), value)
        representatives[value] = rep
        totals[rep] = totals.get(rep, 0) + counts[value]
    return totals, representatives


def build_package(column: str, counts: dict) -> dict:
    """The disclosure package; raises ``LD_GROUPING_TOO_MANY`` past 200."""
    values = [{"value": value, "rows": rows} for value, rows in
              sorted(counts.items(), key=lambda item: (-item[1], item[0]))]
    if len(values) > GROUPING_LIMIT:
        grouping_too_many()
    return {"column": column, "distinct": len(values), "values": values}


def check_response(response: dict, counts: dict) -> list:
    """Validated per-value rows: ``{value, group, rows, state}``."""
    if not isinstance(response, dict) or set(response) != {"groups"} \
            or not isinstance(response["groups"], list):
        _invalid_response("Grouping response must be {groups:[…]} only")
    assigned: dict[str, str] = {}
    for entry in response["groups"]:
        if not isinstance(entry, dict) or set(entry) != {"name", "values"}:
            _invalid_response("Each group must be {name, values} only")
        name, values = entry["name"], entry["values"]
        if not isinstance(name, str) or not 1 <= len(name) <= MAX_GROUP_NAME_CHARS:
            _invalid_response("Group names must be 1-100 characters")
        if not isinstance(values, list):
            _invalid_response("Group values must be a list")
        for value in values:
            if not isinstance(value, str):
                _invalid_response("Group values must be strings")
            if value not in counts:
                continue  # foreign value: dropped, never invented
            if value in assigned:
                _invalid_response("A value was placed in two groups")
            assigned[value] = name
    return [{"value": value, "group": assigned.get(value), "rows": rows,
             "state": "proposed" if value in assigned else "unassigned"}
            for value, rows in
            sorted(counts.items(), key=lambda item: (-item[1], item[0]))]


def apply_review(lookup: dict, rows: list) -> None:
    """Merge user review rows into a pending grouping.

    Every known value must appear exactly once; ``group`` null keeps the
    row ``unassigned``, otherwise state must be ``proposed`` or
    ``approved``.  Anything else is ``INVALID_REQUEST`` (client-side
    error, not a codex failure).
    """
    known = {k: dict(v) for k, v in lookup["rows"].items()}
    if not isinstance(rows, list) or len(rows) != len(known):
        raise InputError("INVALID_REQUEST", "large",
                         "rows must cover every proposed value")
    seen = set()
    for entry in rows:
        if not isinstance(entry, dict) or set(entry) - {"value", "group", "state"}:
            raise InputError("INVALID_REQUEST", "large",
                             "Each row is {value, group, state}")
        value, group, state = entry.get("value"), entry.get("group"), entry.get("state")
        if not isinstance(value, str) or value not in known or value in seen:
            raise InputError("INVALID_REQUEST", "large",
                             "rows must name each value exactly once")
        if group is None:
            state = "unassigned"
        elif (not isinstance(group, str)
                or not 1 <= len(group) <= MAX_GROUP_NAME_CHARS
                or state not in ("proposed", "approved")):
            raise InputError("INVALID_REQUEST", "large",
                             "group must be 1-100 chars and state proposed/approved")
        seen.add(value)
        if known[value]["group"] != group:
            known[value]["source"] = "user" if group is not None else None
        known[value]["group"] = group
        known[value]["state"] = state
    lookup["rows"] = known


def lookup_table(lookup: dict) -> dict:
    """The final ``{value: group}`` map for an approved grouping."""
    return {value: entry["group"] for value, entry in lookup["rows"].items()
            if entry["group"] is not None}
