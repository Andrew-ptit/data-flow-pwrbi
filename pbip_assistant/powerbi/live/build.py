"""Step-9 core: build the semantic model over the MCP adapter and
reconcile it after refresh.

Eleven jobs run in contract order and stop at the first failure.  Every
job is "read the model, compare, then create-or-skip": nothing is deleted
and only the twelve abstract adapter operations are used.  The tool's
mark is the model-level annotations ``LocalDataCopilot.cleanId`` and
``LocalDataCopilot.rulesHash``; a model holding tables without that mark
is refused (``LD_PBI_MODEL_NOT_EMPTY``).  Folder and key checks finish
before the MCP process is even started.  Reconcile compares with
``Decimal``, no tolerance.  ``build_model`` returns the contract result
shape plus an internal exit code (0 done, 1 failed after writes began,
2 rejected before any write).
"""
from decimal import Decimal, InvalidOperation
import threading
import uuid

from .adapter import Adapter
from .clean_input import check_keys, load_folder
from .mcp_client import LiveError
from .mquery import CALENDAR_COLUMNS, calendar_dax, m_table, reconcile_dax

_MARK = "LocalDataCopilot.cleanId"
_MARK_RULES = "LocalDataCopilot.rulesHash"
_MODEL_JOBS = {"parameter", "table", "calendar", "markDate",
               "relationship", "annotation", "refresh", "reconcile"}


def _cols_equal(current, wanted) -> bool:
    got = [{"name": c.get("name"), "type": c.get("type")}
           for c in current or []]
    want = [{"name": c["name"], "type": c["type"]} for c in wanted or []]
    return got == want


def _decimal_eq(observed, expected) -> bool:
    try:
        return Decimal(str(observed)) == Decimal(str(expected))
    except InvalidOperation:
        return False


def calendar_links(model: dict) -> tuple:
    """``(needs Calendar, linked names)`` for one mo_hinh model.

    A Calendar table is needed when any problem uses a date-typed column.
    The link list covers every table with exactly one date column, in
    document order — ``measures`` ships the same list in its AI package,
    so both steps share this one computation.
    """
    per_table = {t["table"]: [c["name"] for c in t["columns"]
                              if c["type"] == "date"]
                 for t in model["tables"]}
    all_dates = {(t, c) for t, cols in per_table.items() for c in cols}
    needed = any((u.get("table"), u.get("column")) in all_dates
                 for p in model.get("problems") or []
                 for u in p.get("uses") or [])
    linked = [f"{t}.{cols[0]}" for t, cols in per_table.items()
              if len(cols) == 1]
    return needed, linked


def watch_cancel(adapter, job) -> "threading.Event | None":
    """Kill the MCP child when `job` is cancelled from another thread.

    The contract forbids answering a hung call by re-sending it with a
    short timeout, so a cancelled job cannot simply wait out the blocked
    MCP call.  This daemon thread polls the job's cancelled flag and
    closes the adapter instead: the pending call fails fast with
    ``LD_PBI_MCP_TIMEOUT`` and the job settles as ``cancelled`` with no
    child left behind.  Returns the stop event to set when the worker
    finishes, or ``None`` when there is nothing cancellable.
    """
    if job is None or getattr(job, "cancelled", None) is None:
        return None
    stop = threading.Event()

    def _watch() -> None:
        while not stop.wait(0.05):
            if job.cancelled:
                try:
                    adapter.close()
                except Exception:
                    pass
                return

    threading.Thread(target=_watch, daemon=True,
                     name="pbi-cancel-watch").start()
    return stop


def build_model(clean_dir, mcp_argv, mapping: str = "microsoft",
                instance_id: str | None = None, timeout: float = 30.0,
                job=None) -> dict:
    """Run the eleven jobs; return ``{"result", "exit"}``."""
    result = {"buildId": "pbi_" + uuid.uuid4().hex[:12],
              "cleanId": None, "instanceTitle": None,
              "steps": [], "calendar": {"created": False, "from": None,
                                        "to": None, "linked": []},
              "reconcile": None, "notes": []}
    steps = result["steps"]
    outcome = {"result": result, "exit": 0, "writes": False,
               "lines": []}
    current = {"step": None, "name": None}

    def at(step, name=None):
        current["step"] = step
        current["name"] = name
        current["recorded"] = False
        if job is not None:
            check = getattr(job, "check_cancelled", None)
            if check is not None:
                check()

    def record(state, code=None):
        word = ("MISMATCH" if code == "LD_PBI_RECONCILE_MISMATCH"
                else {"ok": "OK", "skip": "SKIP"}.get(state, "FAIL"))
        entry = [word, current["step"]]
        if current["name"]:
            entry.append(str(current["name"]))
        if state == "fail" and code:
            entry.append(code)
        outcome["lines"].append(entry)
        if current["step"] in _MODEL_JOBS:
            steps.append({"step": current["step"],
                          "name": current["name"], "state": state})
        current["recorded"] = True

    adapter = None
    cancel_watch = None
    try:
        at("folder")
        folder = load_folder(clean_dir)
        result["cleanId"] = folder.clean_id
        record("ok")
        at("keys")
        check_keys(folder)
        record("ok")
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
        result["instanceTitle"] = inst.get("title")
        current["name"] = inst.get("title")
        record("ok")
        at("model")
        state = adapter.read_model()
        existing = {t["name"]: t for t in state.get("tables") or []}
        annotations = state.get("annotations") or {}
        if existing and _MARK not in annotations:
            raise LiveError("LD_PBI_MODEL_NOT_EMPTY",
                            "model has tables without the tool mark")
        record("ok")
        at("parameter", "CleanDataFolder")
        outcome["writes"] = True
        if (state.get("parameters") or {}).get("CleanDataFolder") \
                == str(folder.path):
            record("skip")
        else:
            adapter.upsert_parameter("CleanDataFolder", str(folder.path))
            record("ok")
        for table in sorted(folder.model["tables"],
                            key=lambda t: t["table"]):
            at("table", table["table"])
            expression = m_table(table["file"], table["columns"])
            current_table = existing.get(table["table"])
            if current_table is not None \
                    and current_table.get("mExpression") == expression \
                    and _cols_equal(current_table.get("columns"),
                                    table["columns"]):
                record("skip")
            else:
                adapter.upsert_table(table["table"], expression,
                                     table["columns"])
                record("ok")
        cal_needed, cal_linked = calendar_links(folder.model)
        calendar_rels = []
        if cal_needed:
            if folder.year_min is None:
                result["notes"].append(
                    "không xác định được khoảng năm cho Calendar")
            else:
                dax = calendar_dax(folder.year_min, folder.year_max)
                current_cal = existing.get("Calendar")
                at("calendar", "Calendar")
                if current_cal is not None \
                        and current_cal.get("daxExpression") == dax \
                        and _cols_equal(current_cal.get("columns"),
                                        CALENDAR_COLUMNS):
                    record("skip")
                else:
                    adapter.upsert_calculated_table(
                        "Calendar", dax, CALENDAR_COLUMNS)
                    record("ok")
                at("markDate", "Calendar.Date")
                if current_cal is not None \
                        and current_cal.get("marked") \
                        and current_cal.get("dateColumn") == "Date":
                    record("skip")
                else:
                    adapter.mark_date_table("Calendar", "Date")
                    record("ok")
                result["calendar"].update({
                    "created": True,
                    "from": f"{folder.year_min}-01-01",
                    "to": f"{folder.year_max}-12-31"})
                result["calendar"]["linked"] = list(cal_linked)
                result["notes"].append(
                    "Tắt Auto Date/Time thủ công trong Power BI nếu bật")
                for table in folder.model["tables"]:
                    date_cols = [c["name"] for c in table["columns"]
                                 if c["type"] == "date"]
                    if len(date_cols) == 1:
                        calendar_rels.append({
                            "fromTable": table["table"],
                            "fromColumn": date_cols[0],
                            "toTable": "Calendar", "toColumn": "Date"})
                    elif len(date_cols) > 1:
                        result["notes"].append(
                            f"không tự nối Calendar cho "
                            f"{table['table']}: {len(date_cols)} cột date")
        existing_rels = state.get("relationships") or []
        rels = sorted(
            calendar_rels
            + [{k: r[k] for k in ("fromTable", "fromColumn", "toTable",
                                  "toColumn")}
               for r in folder.model["relationships"]],
            key=lambda r: (r["fromTable"], r["fromColumn"]))
        for rel in rels:
            name = (f"{rel['fromTable']}.{rel['fromColumn']}"
                    f"->{rel['toTable']}.{rel['toColumn']}")
            at("relationship", name)
            if any(er.get("fromTable") == rel["fromTable"]
                   and er.get("fromColumn") == rel["fromColumn"]
                   and er.get("toTable") == rel["toTable"]
                   and er.get("toColumn") == rel["toColumn"]
                   for er in existing_rels):
                record("skip")
            else:
                adapter.upsert_relationship(
                    rel["fromTable"], rel["fromColumn"],
                    rel["toTable"], rel["toColumn"])
                record("ok")
        for key, value in ((_MARK, folder.clean_id),
                           (_MARK_RULES, folder.rules_hash)):
            at("annotation", key)
            if annotations.get(key) == value:
                record("skip")
            else:
                adapter.set_annotation(key, value)
                record("ok")
        at("refresh", "all")
        all_tables = sorted(
            [t["table"] for t in folder.model["tables"]]
            + (["Calendar"] if result["calendar"]["created"] else []))
        try:
            adapter.refresh(all_tables)
        except LiveError as err:
            if err.code == "LD_PBI_MCP_TIMEOUT":
                raise
            raise LiveError("LD_PBI_REFRESH_FAILED", "refresh failed")
        record("ok")
        result["reconcile"] = {"allMatch": True, "tables": []}
        for table in sorted(folder.model["tables"],
                            key=lambda t: t["table"]):
            at("reconcile", table["table"])
            totals = folder.control_totals(table["table"])
            answer = adapter.run_dax(reconcile_dax(
                table["table"], [c["column"] for c in totals]))
            cols = answer.get("columns") or []
            row = (answer.get("rows") or [[]])[0]
            values = {cols[i]: row[i]
                      for i in range(min(len(cols), len(row)))}
            expected_rows = folder.rows_expected(table["table"])
            entry = {"table": table["table"],
                     "rows": {"expected": expected_rows,
                              "observed": values.get("rows"),
                              "match": _decimal_eq(values.get("rows"),
                                                 expected_rows)},
                     "totals": []}
            mismatch = "rows" if not entry["rows"]["match"] else None
            for total in totals:
                observed = values.get(total["column"])
                matched = _decimal_eq(observed, total["sum"])
                entry["totals"].append(
                    {"column": total["column"], "expected": total["sum"],
                     "observed": observed, "match": matched})
                if not matched and mismatch is None:
                    mismatch = total["column"]
            result["reconcile"]["tables"].append(entry)
            if mismatch is not None:
                result["reconcile"]["allMatch"] = False
                err = LiveError("LD_PBI_RECONCILE_MISMATCH",
                                f"{table['table']}.{mismatch}")
                err.table = table["table"]
                err.column = mismatch
                raise err
            record("ok")
    except LiveError as err:
        if current["step"] is not None and not current.get("recorded"):
            record("fail", err.code)
        result["error"] = {"code": err.code}
        if err.detail:
            result["error"]["detail"] = err.detail
        if getattr(err, "table", None):
            result["error"]["table"] = err.table
        if getattr(err, "column", None):
            result["error"]["column"] = err.column
        outcome["exit"] = 1 if outcome["writes"] else 2
    finally:
        if cancel_watch is not None:
            cancel_watch.set()
        if adapter is not None:
            adapter.close()
    return outcome
