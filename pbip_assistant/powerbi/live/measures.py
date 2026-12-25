"""Step-10 core: propose, test and create DAX measures over the adapter.

The responder is a plain callable ``(payload) -> dict`` — the CLI wires
either the scripted file responder (``--responder-file``) or the real AI
adapter; this module never imports one.  Seven checks run in contract
order per proposal: shape/limits, table+groupBy membership, reference
scan (string literals stripped first), forbidden keywords, the verbatim
run-test queries, exactly one repair round on a ``syntax`` error, then
the name-conflict pass.  ``upsert_measure`` only runs for proposals the
caller approved and only while they are ``tested``; the tool-created set
lives in the model-level ``LocalDataCopilot.measures`` annotation (a
sorted JSON list).  No cell value, row count, total, path or window
title ever leaves this module; group-row values are counted and
discarded.
"""
from decimal import Decimal, InvalidOperation
import hashlib
import json
import re
import unicodedata

from .adapter import Adapter, DaxError
from .build import calendar_links, watch_cancel
from .clean_input import load_folder
from .mcp_client import LiveError
from .mquery import CALENDAR_COLUMNS, measure_test_dax, reconcile_dax

_MARK = "LocalDataCopilot.cleanId"
_MARK_MEASURES = "LocalDataCopilot.measures"
_NAME_LIMIT = 100
_EXPR_LIMIT = 4000
_FORBIDDEN_WORDS = ("EVALUATE", "DEFINE", "EXTERNALMEASURE")
_FORBIDDEN_TOKENS = ("//", "/*", "--")
_PAYLOAD_KEYS = {"prompt", "metric", "tables", "relationships",
                 "calendar", "uses"}
_RESPONSE_KEYS = {"name", "table", "expression", "groupBy"}
_REF_RE = re.compile(
    r"(?:'((?:[^']|'')+)'|([A-Za-z_][A-Za-z0-9_.]*))?\s*"
    r"\[((?:[^\]]|\]\])+)\]")


def measure_id(problem_id: str, name: str, expression: str) -> str:
    """``"ms_"`` + first 12 hex chars of SHA-256 over the triple."""
    return "ms_" + hashlib.sha256(json.dumps(
        [problem_id, name, expression],
        ensure_ascii=False).encode("utf-8")).hexdigest()[:12]


def _decimal_eq(observed, expected) -> bool:
    try:
        return Decimal(str(observed)) == Decimal(str(expected))
    except InvalidOperation:
        return False


def _has_control(text) -> bool:
    return not isinstance(text, str) or any(
        unicodedata.category(ch)[0] == "C" for ch in text)


def _strip_strings(expression: str) -> str:
    """Replace every ``"…"`` DAX literal (``""`` is the escape) by a space."""
    out = []
    index = 0
    length = len(expression)
    while index < length:
        if expression[index] == '"':
            index += 1
            while index < length:
                if expression[index] == '"':
                    if index + 1 < length \
                            and expression[index + 1] == '"':
                        index += 2
                        continue
                    index += 1
                    break
                index += 1
            out.append(" ")
        else:
            out.append(expression[index])
            index += 1
    return "".join(out)


def _references(expression: str) -> tuple:
    """``(qualified refs, bare names)`` found outside string literals."""
    qualified = set()
    bare = set()
    for match in _REF_RE.finditer(_strip_strings(expression)):
        quoted_t, plain_t, column = match.groups()
        column = column.replace("]]", "]")
        if quoted_t is not None:
            qualified.add((quoted_t.replace("''", "'"), column))
        elif plain_t is not None:
            qualified.add((plain_t, column))
        else:
            bare.add(column)
    return qualified, bare


def _forbidden(expression: str) -> bool:
    text = _strip_strings(expression)
    for token in _FORBIDDEN_TOKENS:
        if token in text:
            return True
    for word in _FORBIDDEN_WORDS:
        if re.search(r"(?<![A-Za-z0-9_])" + word + r"(?![A-Za-z0-9_])",
                     text, re.IGNORECASE):
            return True
    return False


def _value_type(value) -> str:
    if value is None:
        return "blank"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, (int, float)):
        return "number"
    return "text"


def _responder_code(err: Exception) -> str:
    code = getattr(err, "code", None)
    return code if isinstance(code, str) and code \
        else type(err).__name__


def propose_measures(clean_dir, mcp_argv, responder, mapping="microsoft",
                     instance_id=None, approve=None, timeout: float = 30.0,
                     job=None) -> dict:
    """Run the step-10 jobs; return ``{"result", "exit", "lines"}``."""
    result = {"measures": []}
    outcome = {"result": result, "exit": 0, "lines": []}
    lines = outcome["lines"]
    entries = []
    approve_lines = []
    emitted = False

    def at(*_args):
        if job is not None:
            check = getattr(job, "check_cancelled", None)
            if check is not None:
                check()

    adapter = None
    cancel_watch = None
    try:
        at("folder")
        folder = load_folder(clean_dir)
        lines.append(["OK", "folder"])
        problems = folder.model.get("problems") or []
        if not problems:
            raise LiveError("LD_PBI_NO_PROBLEMS",
                            "mo_hinh.json has no problems")
        at("connect")
        adapter = Adapter(mcp_argv, mapping=mapping, timeout=timeout)
        cancel_watch = watch_cancel(adapter, job)
        instances = adapter.list_instances()
        if not instances:
            raise LiveError("LD_PBI_NOT_RUNNING",
                            "no Power BI Desktop window")
        inst = None
        if instance_id is not None:
            inst = next((i for i in instances
                         if i.get("instanceId") == instance_id), None)
            if inst is None:
                raise LiveError("LD_PBI_INSTANCE_UNKNOWN",
                                "instance not listed")
        elif len(instances) > 1:
            raise LiveError("LD_PBI_INSTANCE_UNKNOWN",
                            f"{len(instances)} windows")
        else:
            inst = instances[0]
        adapter.connect(inst["instanceId"])
        lines.append(["OK", "connect", str(inst.get("title"))])
        at("built")
        state = adapter.read_model()
        annotations = state.get("annotations") or {}
        if annotations.get(_MARK) != folder.clean_id:
            raise LiveError("LD_PBI_BUILD_REQUIRED",
                            "model was not built for this cleanId")
        for table in sorted(folder.model["tables"],
                            key=lambda t: t["table"]):
            totals = folder.control_totals(table["table"])
            answer = adapter.run_dax(reconcile_dax(
                table["table"], [c["column"] for c in totals]))
            cols = answer.get("columns") or []
            row = (answer.get("rows") or [[]])[0]
            values = {cols[i]: row[i]
                      for i in range(min(len(cols), len(row)))}
            if not _decimal_eq(values.get("rows"),
                               folder.rows_expected(table["table"])) \
                    or not all(_decimal_eq(values.get(c["column"]),
                                           c["sum"]) for c in totals):
                raise LiveError("LD_PBI_BUILD_REQUIRED",
                                "reconcile no longer matches")
        lines.append(["OK", "built"])

        # -- payload parts (structure only, contract step 10) --------------
        model_tables = sorted(folder.model["tables"],
                              key=lambda t: t["table"])
        known = {t["table"]: {c["name"] for c in t["columns"]}
                 for t in model_tables}
        cal_needed, cal_linked = calendar_links(folder.model)
        tables_payload = [{"name": t["table"], "kind": t.get("kind"),
                           "keys": list(t.get("keys") or []),
                           "columns": [{"name": c["name"],
                                        "type": c["type"]}
                                       for c in t["columns"]]}
                          for t in model_tables]
        calendar_payload = None
        model_table_names = {t.get("name")
                             for t in state.get("tables") or []}
        if cal_needed and "Calendar" in model_table_names:
            tables_payload.append({"name": "Calendar", "kind": "calendar",
                                   "keys": ["Date"],
                                   "columns": CALENDAR_COLUMNS})
            known["Calendar"] = {c["name"] for c in CALENDAR_COLUMNS}
            calendar_payload = {"table": "Calendar", "dateColumn": "Date",
                                "linked": cal_linked}
        rels_payload = sorted(
            [{"from": f"{r['fromTable']}.{r['fromColumn']}",
              "to": f"{r['toTable']}.{r['toColumn']}"}
             for r in folder.model["relationships"]],
            key=lambda r: (r["from"], r["to"]))
        model_measures = {m.get("name") for m in state.get("measures") or []
                          if isinstance(m.get("name"), str)}
        model_measure_cf = {n.casefold() for n in model_measures}

        def collect(problem, raw):
            entry = {"problemId": problem.get("problemId"), "name": None,
                     "table": None, "expression": None, "state": None,
                     "reason": None, "test": None, "repaired": False}
            if isinstance(raw, dict):
                for key in ("name", "table", "expression"):
                    if isinstance(raw.get(key), str):
                        entry[key] = raw[key]
            entries.append(entry)
            return entry

        # Phase 1: one responder call per problem.
        raws = []
        payloads = []
        for problem in problems:
            at("propose", problem.get("problemId"))
            payload = {"prompt": problem.get("prompt"),
                       "metric": problem.get("metric"),
                       "tables": tables_payload,
                       "relationships": rels_payload,
                       "calendar": calendar_payload,
                       "uses": list(problem.get("uses") or [])}
            if set(payload) != _PAYLOAD_KEYS:
                raise LiveError("LD_INTERNAL", "payload keys")
            payloads.append(payload)
            try:
                raw = responder(payload)
            except Exception as err:  # adapter failure: this problem only
                entry = collect(problem, None)
                entry["state"] = "error"
                entry["reason"] = _responder_code(err)
                raws.append(None)
            else:
                raws.append(raw)
                collect(problem, raw)
        batch_names = {r["name"].casefold() for r in raws
                       if isinstance(r, dict)
                       and isinstance(r.get("name"), str)}

        # Phase 2: contract checks 1-6 per proposal, in problem order.
        for index, raw in enumerate(raws):
            entry = entries[index]
            if entry["state"] is not None:
                continue
            at("check", entry["problemId"])
            attempt = 0
            while True:
                reason = _shape_error(raw)
                if reason is None:
                    reason = _semantic_error(
                        raw, known, model_measure_cf,
                        batch_names - {raw["name"].casefold()})
                if reason is not None:
                    entry.update(state="rejected", reason=reason)
                    break
                try:
                    entry["test"] = _run_test(
                        adapter, raw["table"], raw["name"],
                        raw["expression"], raw.get("groupBy"))
                except DaxError as err:
                    if err.kind == "syntax" and attempt == 0:
                        attempt += 1
                        at("repair", entry["problemId"])
                        retry = dict(payloads[index])
                        retry["previous"] = {
                            "expression": raw["expression"],
                            "errorKind": "syntax"}
                        try:
                            raw = responder(retry)
                        except Exception as rerr:
                            entry.update(state="error",
                                         reason=_responder_code(rerr))
                            break
                        if isinstance(raw, dict):
                            for key in ("name", "table", "expression"):
                                if isinstance(raw.get(key), str):
                                    entry[key] = raw[key]
                        continue
                    entry.update(state="error", reason=err.kind)
                    break
                entry.update(state="tested", repaired=attempt > 0)
                break
            if isinstance(raw, dict):
                for key in ("name", "table", "expression"):
                    if isinstance(raw.get(key), str):
                        entry[key] = raw[key]

        # Contract check 7: name conflicts among tested proposals.
        by_name = {}
        for entry in entries:
            if entry["state"] == "tested" and entry["name"]:
                by_name.setdefault(entry["name"].casefold(), []).append(
                    entry)
        for group in by_name.values():
            if len(group) == 1:
                continue
            if len({g["expression"] for g in group}) == 1:
                for dup in group[1:]:
                    dup["state"] = "merged"
            else:
                for entry in group:
                    entry.update(state="conflict",
                                 reason="LD_MEASURE_CONFLICT")

        # Approve: create only what is asked for and still tested.
        if approve is not None:
            at("create")
            tool_names = _tool_names(annotations)
            tool_cf = {n.casefold() for n in tool_names}
            foreign_cf = {m["name"].casefold()
                          for m in state.get("measures") or []
                          if isinstance(m.get("name"), str)
                          and m["name"].casefold() not in tool_cf}
            if approve == "all":
                wanted = [e for e in entries if e["state"] == "tested"]
            else:
                wanted_cf = {n.strip().casefold()
                             for n in approve.split(",") if n.strip()}
                wanted = []
                for name_cf in wanted_cf:
                    match = next(
                        (e for e in entries
                         if isinstance(e.get("name"), str)
                         and e["name"].casefold() == name_cf), None)
                    if match is None or match["state"] != "tested":
                        approve_lines.append(
                            ["FAIL", name_cf,
                             "[LD_PBI_MEASURE_NOT_READY]"])
                        outcome["exit"] = 1
                    elif match not in wanted:
                        wanted.append(match)
            _create_on_adapter(adapter, state, wanted, tool_names,
                               foreign_cf, result, outcome)

        _emit_measures(entries, result, outcome, lines)
        emitted = True
        lines.extend(approve_lines)
    except LiveError as err:
        result["error"] = {"code": err.code}
        if err.detail:
            result["error"]["detail"] = err.detail
        for entry in entries:
            if entry["state"] is None:
                entry.update(state="error", reason=err.code)
        if not emitted:
            _emit_measures(entries, result, outcome, lines)
        lines.extend(approve_lines)
        if outcome["exit"] == 0:
            outcome["exit"] = 2
    finally:
        if cancel_watch is not None:
            cancel_watch.set()
        if adapter is not None:
            adapter.close()
    return outcome


def create_measures(clean_dir, mcp_argv, items, mapping: str = "microsoft",
                    instance_id=None, timeout: float = 30.0,
                    job=None) -> dict:
    """Create already-tested proposals on the built model; no responder.

    ``items`` are session-recorded proposal dicts (each carries
    ``problemId``/``name``/``table``/``expression`` and optionally
    ``measureId``).  The command connects, re-checks the build stamp,
    upserts the listed measures in order, verifies the read-back and
    stamps ``LocalDataCopilot.measures`` — the same creation path the
    CLI's ``--approve`` uses through ``_create_on_adapter``.  Returns
    ``{"result", "exit", "lines"}`` with ``result["measures"]`` in the
    same shape as :func:`propose_measures`.
    """
    result = {"measures": []}
    outcome = {"result": result, "exit": 0, "lines": []}
    entries = [{"problemId": item.get("problemId"),
                "name": item.get("name"), "table": item.get("table"),
                "expression": item.get("expression"),
                "measureId": item.get("measureId"), "state": "tested",
                "reason": None, "test": None, "repaired": False}
               for item in items]
    adapter = None
    cancel_watch = None

    def _emit() -> None:
        for entry in entries:
            if entry["measureId"] is None and entry["name"] \
                    and entry["expression"]:
                entry["measureId"] = measure_id(
                    entry["problemId"], entry["name"],
                    entry["expression"])
            result["measures"].append({
                "measureId": entry["measureId"],
                "problemId": entry["problemId"],
                "name": entry["name"],
                "table": entry["table"],
                "expression": entry["expression"],
                "state": entry["state"],
                "reason": entry["reason"],
                "test": entry["test"],
                "repaired": entry["repaired"]})
            if entry["state"] in ("rejected", "error", "conflict"):
                outcome["exit"] = 1

    try:
        folder = load_folder(clean_dir)
        adapter = Adapter(mcp_argv, mapping=mapping, timeout=timeout)
        cancel_watch = watch_cancel(adapter, job)
        instances = adapter.list_instances()
        if not instances:
            raise LiveError("LD_PBI_NOT_RUNNING",
                            "no Power BI Desktop window")
        inst = None
        if instance_id is not None:
            inst = next((i for i in instances
                         if i.get("instanceId") == instance_id), None)
            if inst is None:
                raise LiveError("LD_PBI_INSTANCE_UNKNOWN",
                                "instance not listed")
        elif len(instances) > 1:
            raise LiveError("LD_PBI_INSTANCE_UNKNOWN",
                            f"{len(instances)} windows")
        else:
            inst = instances[0]
        adapter.connect(inst["instanceId"])
        state = adapter.read_model()
        annotations = state.get("annotations") or {}
        if annotations.get(_MARK) != folder.clean_id:
            raise LiveError("LD_PBI_BUILD_REQUIRED",
                            "model was not built for this cleanId")
        tool_names = _tool_names(annotations)
        tool_cf = {n.casefold() for n in tool_names}
        foreign_cf = {m["name"].casefold()
                      for m in state.get("measures") or []
                      if isinstance(m.get("name"), str)
                      and m["name"].casefold() not in tool_cf}
        wanted = [e for e in entries
                  if isinstance(e["name"], str)
                  and isinstance(e["table"], str)
                  and isinstance(e["expression"], str)]
        _create_on_adapter(adapter, state, wanted, tool_names,
                           foreign_cf, result, outcome)
        _emit()
    except LiveError as err:
        result["error"] = {"code": err.code}
        if err.detail:
            result["error"]["detail"] = err.detail
        for entry in entries:
            if entry["state"] == "tested":
                entry.update(state="error", reason=err.code)
        if not result["measures"]:
            _emit()
        if outcome["exit"] == 0:
            outcome["exit"] = 2
    finally:
        if cancel_watch is not None:
            cancel_watch.set()
        if adapter is not None:
            adapter.close()
    return outcome


def _create_on_adapter(adapter, state, wanted, tool_names, foreign_cf,
                       result, outcome) -> None:
    """Upsert each wanted entry, verify read-back, stamp in ``finally``.

    An ``upsert_measure`` failure marks its own entry ``error`` and still
    runs the read-back: measures that did land get ``created`` and the
    ``LocalDataCopilot.measures`` annotation is updated for exactly those.
    """
    created = []
    try:
        for entry in wanted:
            if entry["name"].casefold() in foreign_cf:
                entry.update(state="conflict",
                             reason="LD_MEASURE_CONFLICT")
                continue
            try:
                adapter.upsert_measure(entry["table"], entry["name"],
                                       entry["expression"])
            except LiveError as err:
                entry.update(state="error", reason=err.code)
                raise
            created.append(entry)
    finally:
        done = []
        if created:
            try:
                back = adapter.read_model()
            except LiveError:
                back = None
            back_measures = {m.get("name"): m
                             for m in (back or {}).get("measures") or []}
            for entry in created:
                got = back_measures.get(entry["name"])
                if got is not None and got.get("expression") \
                        == entry["expression"]:
                    entry["state"] = "created"
                    done.append(entry)
                else:
                    entry.update(state="error", reason="verify")
                    outcome["exit"] = 1
            if done:
                stamp = sorted(set(tool_names)
                               | {e["name"] for e in done})
                try:
                    adapter.set_annotation(
                        _MARK_MEASURES,
                        json.dumps(stamp, ensure_ascii=False))
                except LiveError as aerr:
                    result["error"] = {"code": aerr.code}
                    if aerr.detail:
                        result["error"]["detail"] = aerr.detail
                    outcome["exit"] = 1


def _emit_measures(entries, result, outcome, lines) -> None:
    """Fold the per-proposal entries into ``result["measures"]`` + lines."""
    for entry in entries:
        if entry["state"] == "merged":
            continue
        entry["measureId"] = measure_id(
            entry["problemId"], entry["name"], entry["expression"]) \
            if entry["name"] and entry["expression"] else None
        result["measures"].append({
            "measureId": entry["measureId"],
            "problemId": entry["problemId"],
            "name": entry["name"],
            "table": entry["table"],
            "expression": entry["expression"],
            "state": entry["state"],
            "reason": entry["reason"],
            "test": entry["test"],
            "repaired": entry["repaired"]})
        line = [entry["state"], entry["name"] or "?"]
        if entry["reason"]:
            line.append(f"[{entry['reason']}]")
        lines.append(line)
        if entry["state"] in ("rejected", "error", "conflict"):
            outcome["exit"] = 1


def _shape_error(raw) -> str | None:
    """Contract check 1: closed response shape and limits."""
    if not isinstance(raw, dict) or set(raw) != _RESPONSE_KEYS:
        return "invalid"
    name, expression = raw["name"], raw["expression"]
    if not isinstance(name, str) or not 1 <= len(name) <= _NAME_LIMIT \
            or "[" in name or "]" in name or _has_control(name):
        return "invalid"
    if not isinstance(expression, str) \
            or not 1 <= len(expression) <= _EXPR_LIMIT:
        return "invalid"
    if not isinstance(raw.get("table"), str):
        return "invalid"
    group_by = raw.get("groupBy")
    if group_by is not None and (not isinstance(group_by, dict)
                                 or set(group_by) != {"table", "column"}
                                 or not isinstance(group_by["table"], str)
                                 or not isinstance(group_by["column"], str)):
        return "invalid"
    return None


def _semantic_error(raw, known: dict, model_measure_cf: set,
                    batch_cf: set) -> str | None:
    """Contract checks 2-4: membership, references, forbidden keywords."""
    if raw["table"] not in known:
        return "unknown_object"
    group_by = raw.get("groupBy")
    if group_by is not None and (group_by["table"] not in known
                                 or group_by["column"]
                                 not in known[group_by["table"]]):
        return "unknown_object"
    qualified, bare = _references(raw["expression"])
    for table, column in qualified:
        if table not in known or column not in known[table]:
            return "unknown_object"
    for name in bare:
        if name.casefold() not in model_measure_cf \
                and name.casefold() not in batch_cf:
            return "unknown_object"
    if _forbidden(raw["expression"]):
        return "forbidden"
    return None


def _run_test(adapter, table, name, expression, group_by) -> dict:
    """Contract check 5: run the verbatim probes; keep only the summary."""
    queries = measure_test_dax(table, name, expression, group_by)
    answer = adapter.run_dax(queries[0])
    row = (answer.get("rows") or [[]])[0]
    value = row[0] if row else None
    group_rows = None
    if group_by is not None:
        grouped = adapter.run_dax(queries[1])
        group_rows = len(grouped.get("rows") or [])
    return {"valueType": _value_type(value),
            "value": None if value is None else str(value),
            "isBlank": value is None,
            "groupRows": group_rows}


def _tool_names(annotations: dict) -> list:
    raw = annotations.get(_MARK_MEASURES)
    if not isinstance(raw, str):
        return []
    try:
        names = json.loads(raw)
    except ValueError:
        return []
    return [n for n in names if isinstance(n, str)]
