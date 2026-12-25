"""Step 4b of the large-source workflow: key normalisation (feature 017).

Routes ``keys/list|propose|edit|approve|remove`` (contract 017, "Bước 4b").
State per scan lives in ``app._large_key_rules[scanId]``:
``{"sid", "listed", "version", "rules": [...], "duplicates": {decision_id: entry}}``.

Concurrency and atomicity (milestone 01.1):

- Every mutating route runs its source work in a coordinator job of kind
  ``keys`` (``JobRegistry.start``), so it is exclusive with scans, pass B,
  pass C and other key work of the session (``LD_SCAN_BUSY``) and is
  cancelled by session close.  The worker only computes; it never touches
  session state.  The request waits with ``JobRegistry.wait`` (event based).
- The result is committed under ``KEYS_LOCK`` only if the key state is
  still the same object at the same ``version``; otherwise ``LD_SCAN_BUSY``
  and nothing changes.  ``cards/start``, ``duplicate-decision`` and session
  close read or change the related state under the same lock, so no request
  observes a half-applied key change.  The lock is never held while a file
  is read or a job is awaited.
- A key-rule change voids pass B and everything after it (LD-FR81).
No route here calls an AI adapter.
"""
from __future__ import annotations

from http import HTTPStatus
import secrets
import threading
from pathlib import Path

from pbip_assistant.errors import InputError
from pbip_assistant.sources.stream import keys as key_mod
from pbip_assistant.sources.stream.normalise import canonical_ops

KEYS_LOCK = threading.RLock()


def _fail(code, detail):
    raise InputError(code, "large", detail)


def key_state(app, session_id, scan_id) -> dict | None:
    with KEYS_LOCK:
        state = getattr(app, "_large_key_rules", {}).get(scan_id)
        return state if state is not None and state["sid"] == session_id else None


def effective_duplicate_keys(app, session_id, scan_id, result) -> list:
    """Pass-A ``duplicateKeys`` alongside independently decided key-rule entries."""
    with KEYS_LOCK:
        state = key_state(app, session_id, scan_id)
        extra = {key: dict(entry) for key, entry in state["duplicates"].items()} \
            if state else {}
    return list(result["duplicateKeys"]) + sorted(
        extra.values(), key=lambda entry: (entry["table"], entry["columns"]))



def approved_key_rules(app, session_id, scan_id) -> list:
    with KEYS_LOCK:
        state = key_state(app, session_id, scan_id)
        return [{**rule, "params": dict(rule["params"]),
                 "appliesTo": list(rule["appliesTo"])}
                for rule in (state or {}).get("rules", []) if rule["state"] == "approved"]


def pending_key_rules(app, session_id, scan_id) -> bool:
    with KEYS_LOCK:
        state = key_state(app, session_id, scan_id)
        return any(rule["state"] != "approved" for rule in (state or {}).get("rules", []))


def close_key_state(app, session_id) -> None:
    with KEYS_LOCK:
        store = getattr(app, "_large_key_rules", None)
        if store:
            for scan_id in [key for key, entry in store.items() if entry["sid"] == session_id]:
                store.pop(scan_id, None)


def pass_b_key_rules(app, session_id, scan_id, result, retained) -> dict:
    """``{column: {"ops", "tables", "retained", "tableIds"}}`` for pass B; the
    normalised "one"-side set is built inside the pass-B worker."""
    ids = {table["name"]: table["tableId"] for table in result["dataModel"]["tables"]}
    out = {}
    for rule in approved_key_rules(app, session_id, scan_id):
        column = rule["params"]["column"]
        tables = sorted({to_name for _f, to_name, _r in key_mod.key_relations(result, column)})
        out[column] = {"ops": list(rule["params"]["ops"]), "tables": tables,
                       "retained": retained, "tableIds": ids}
    return out


def pass_c_key_rules(app, session_id, scan_id) -> dict:
    """``{column: {"ops", "tables"}}`` for pass C."""
    return {rule["params"]["column"]: {"ops": list(rule["params"]["ops"]),
                                       "tables": list(rule["appliesTo"])}
            for rule in approved_key_rules(app, session_id, scan_id)}


class LargeKeyEndpoints:
    KEYS_ROUTES = {"/api/large/keys/list", "/api/large/keys/propose",
                   "/api/large/keys/edit", "/api/large/keys/approve",
                   "/api/large/keys/remove"}

    def _post_keys(self, route, body, token, sid):
        {"/api/large/keys/list": self._post_keys_list,
         "/api/large/keys/propose": self._post_keys_propose,
         "/api/large/keys/edit": self._post_keys_edit,
         "/api/large/keys/approve": self._post_keys_approve,
         "/api/large/keys/remove": self._post_keys_remove}[route](body, token, sid)

    # -- state and jobs -----------------------------------------------------

    def _key_scan(self, token, sid, scan_id):
        """(result, inputs, state, version); creates the key state once."""
        saved, inputs, _decisions = self._scan_state(sid, scan_id)
        result = self.app.large_jobs.result(token, saved[1])
        with KEYS_LOCK:
            store = getattr(self.app, "_large_key_rules", None)
            if store is None:
                store = {}
                self.app._large_key_rules = store
            state = store.get(scan_id)
            if state is None or state["sid"] != sid:
                store[scan_id] = state = {"sid": sid, "listed": False, "version": 0,
                                          "rules": [], "duplicates": {}}
            return result, inputs, state, state["version"]

    def _source(self, sid, scan_id, result, inputs, context):
        _, root, selection, stamps = inputs
        ids = {table["name"]: table["tableId"] for table in result["dataModel"]["tables"]}
        return key_mod.KeySource(Path(root), stamps, selection,
                                 self._value_counts(sid, scan_id), ids, context)

    def _run_keys_job(self, token, compute):
        """Run ``compute(context)`` as an exclusive ``keys`` job and return its
        result; job failures keep their code, file and row in the error."""
        status = self.app.large_jobs.start_and_wait(token, compute, kind="keys")
        if status["state"] == "done":
            return status["result"]
        if status["state"] == "failed":
            error = status.get("error") or {}
            where = ", ".join(f"{key}={error[key]}" for key in ("fileName", "rowNumber")
                              if error.get(key) is not None)
            _fail(error.get("code") or "LD_SOURCE_UNREADABLE",
                  "Key work failed" + (f" ({where})" if where else ""))
        _fail("LD_JOB_UNKNOWN", "Key work was cancelled")

    def _commit(self, scan_id, state, version, apply):
        """Apply ``apply(state)`` atomically if nothing changed meanwhile."""
        with KEYS_LOCK:
            current = getattr(self.app, "_large_key_rules", {}).get(scan_id)
            if current is not state or self.app.large_jobs.closing(state["sid"]):
                _fail("LD_JOB_UNKNOWN", "The key state was closed meanwhile")
            if state["version"] != version:
                _fail("LD_SCAN_BUSY", "Key rules changed while the request ran")
            changed = apply(state)
            if changed:
                state["version"] += 1
                self._void_after_keys(scan_id)
            return changed

    def _void_after_keys(self, scan_id) -> None:
        """LD-FR81: a key-rule change voids pass B and everything after it."""
        getattr(self.app, "_large_cards", {}).pop(scan_id, None)
        getattr(self.app, "_large_rules", {}).pop(scan_id, None)
        self._drop_problems(scan_id)
        lookups = getattr(self.app, "_large_lookups", {})
        for lookup_id in [key for key, entry in lookups.items() if entry["scanId"] == scan_id]:
            lookups.pop(lookup_id, None)

    def _key_rule(self, sid, rule_id):
        with KEYS_LOCK:
            for scan_id, state in getattr(self.app, "_large_key_rules", {}).items():
                if state["sid"] != sid:
                    continue
                for rule in state["rules"]:
                    if rule["ruleId"] == rule_id:
                        return scan_id, rule["params"]["column"]
        _fail("LD_JOB_UNKNOWN", "Unknown key rule for this session")

    @staticmethod
    def _find(state, rule_id):
        rule = next((item for item in state["rules"] if item["ruleId"] == rule_id), None)
        if rule is None:
            _fail("LD_JOB_UNKNOWN", "Unknown key rule for this session")
        return rule

    def _drop_rule_duplicates(self, scan_id, state, rule_id, keep=()) -> None:
        decisions = getattr(self.app, "_large_duplicate_decisions", {}).get(scan_id, {})
        for table_id in [tid for tid, entry in state["duplicates"].items()
                         if entry["ruleId"] == rule_id and tid not in keep]:
            state["duplicates"].pop(table_id)
            decisions.pop(table_id, None)

    @staticmethod
    def _answer(state, rule):
        return {**rule, "duplicates": [dict(entry) for entry in state["duplicates"].values()
                                       if entry["ruleId"] == rule["ruleId"]]}

    def _rule_document(self, column, ops, origin, relations, preview):
        return {"ruleId": "rule_" + secrets.token_hex(8), "kind": "key_normalise",
                "name": f"Chuẩn hoá khoá {column}", "table": None, "groupId": None,
                "params": {"column": column, "ops": ops},
                "appliesTo": key_mod.applies_to(relations), "origin": origin,
                "state": "proposed", "needs": [], "preview": preview}

    def _compute_rule(self, sid, scan_id, result, inputs, column, ops):
        """Job body: (ops, preview) for ``column``; ``ops`` None → propose."""
        return self._compute_rules(sid, scan_id, result, inputs, [(column, ops)])

    def _compute_rules(self, sid, scan_id, result, inputs, wanted):
        """Job body for several ``(column, ops)``: every spilled key column of
        a table is read in one pass, then each rule is computed."""

        def compute(context):
            source = self._source(sid, scan_id, result, inputs, context)
            try:
                needs: dict = {}
                for column, _ops in wanted:
                    for table in key_mod.applies_to(key_mod.key_relations(result, column)):
                        needs.setdefault(table, set()).add(column)
                source.prefetch(needs)
                found = []
                for column, ops in wanted:
                    relations = key_mod.key_relations(result, column)
                    stores = source.open(key_mod.applies_to(relations), column)
                    chosen = ops if ops is not None else key_mod.propose_ops(relations, stores)
                    found.append((column, {
                        "ops": chosen,
                        "preview": key_mod.preview(relations, chosen, stores) if chosen else None}))
                return found if len(wanted) > 1 else found[0][1]
            finally:
                source.close()
        return compute

    # -- routes -------------------------------------------------------------

    def _post_keys_list(self, body, token, sid):
        if set(body) != {"scanId"} or not isinstance(body["scanId"], str):
            _fail("INVALID_REQUEST", "Expected a scanId")
        scan_id = body["scanId"]
        result, inputs, state, version = self._key_scan(token, sid, scan_id)
        if not state["listed"]:
            columns = []
            for entry in (result.get("notices") or {}).get("keyMatchIfNormalised") or []:
                if entry["matchIfDefault"] and entry["fromColumn"] not in columns:
                    columns.append(entry["fromColumn"])
            computed = []
            if columns:
                computed = self._run_keys_job(token, self._compute_rules(
                    sid, scan_id, result, inputs, [(column, None) for column in columns]))
                if len(columns) == 1:
                    computed = [(columns[0], computed)]

            def apply(state):
                if state["listed"]:
                    return False
                state["listed"] = True
                added = False
                for column, found in computed:
                    if found["ops"] and not any(rule["params"]["column"] == column
                                                for rule in state["rules"]):
                        state["rules"].append(self._rule_document(
                            column, found["ops"], "notice",
                            key_mod.key_relations(result, column), found["preview"]))
                        added = True
                return added
            self._commit(scan_id, state, version, apply)
        with KEYS_LOCK:
            answer = {"rules": [dict(rule) for rule in state["rules"]],
                      "duplicates": [dict(entry) for entry in state["duplicates"].values()]}
        self._json(HTTPStatus.OK, answer)

    def _post_keys_propose(self, body, token, sid):
        if set(body) != {"scanId", "column"} \
                or not all(isinstance(body[key], str) for key in body):
            _fail("INVALID_REQUEST", "Expected scanId and column")
        scan_id, column = body["scanId"], body["column"]
        result, inputs, state, version = self._key_scan(token, sid, scan_id)
        relations = key_mod.key_relations(result, column)
        if not relations:
            _fail("LD_KEY_NOT_RELATED", "The column is not part of a measured relationship")
        with KEYS_LOCK:
            if any(rule["params"]["column"] == column for rule in state["rules"]):
                _fail("LD_KEY_RULE_EXISTS", "A key rule already exists for this column")
        compute = self._compute_rule(sid, scan_id, result, inputs, column, None)

        def run(context):
            found = compute(context)
            if not found["ops"]:
                found = self._compute_rule(sid, scan_id, result, inputs, column,
                                           ["collapse"])(context)
            return found
        found = self._run_keys_job(token, run)
        rule = self._rule_document(column, found["ops"], "manual", relations, found["preview"])

        def apply(state):
            if any(item["params"]["column"] == column for item in state["rules"]):
                _fail("LD_KEY_RULE_EXISTS", "A key rule already exists for this column")
            state["rules"].append(rule)
            return True
        self._commit(scan_id, state, version, apply)
        with KEYS_LOCK:
            answer = self._answer(state, rule)
        self._json(HTTPStatus.OK, answer)

    def _post_keys_edit(self, body, token, sid):
        if set(body) != {"ruleId", "ops"} or not isinstance(body["ruleId"], str):
            _fail("INVALID_REQUEST", "Expected ruleId and ops")
        scan_id, column = self._key_rule(sid, body["ruleId"])
        ops = canonical_ops(body["ops"])
        result, inputs, state, version = self._key_scan(token, sid, scan_id)
        found = self._run_keys_job(
            token, self._compute_rule(sid, scan_id, result, inputs, column, ops))

        def apply(state):
            rule = self._find(state, body["ruleId"])
            rule["params"] = {"column": column, "ops": ops}
            rule["preview"] = found["preview"]
            rule["state"] = "proposed"
            self._drop_rule_duplicates(scan_id, state, rule["ruleId"])
            return True
        self._commit(scan_id, state, version, apply)
        with KEYS_LOCK:
            answer = self._answer(state, self._find(state, body["ruleId"]))
        self._json(HTTPStatus.OK, answer)

    def _post_keys_approve(self, body, token, sid):
        if set(body) != {"ruleId"} or not isinstance(body["ruleId"], str):
            _fail("INVALID_REQUEST", "Expected a ruleId")
        scan_id, column = self._key_rule(sid, body["ruleId"])
        result, inputs, state, version = self._key_scan(token, sid, scan_id)
        with KEYS_LOCK:
            rule = self._find(state, body["ruleId"])
            ops = list(rule["params"]["ops"])
            sides = [side["table"] for side in rule["preview"]["oneSide"]
                     if side["duplicateValues"]]
        _, root, selection, stamps = inputs
        ids = {table["name"]: table["tableId"] for table in result["dataModel"]["tables"]}

        def compute(context):
            # All tables are measured first; nothing is returned partially.
            return {table: key_mod.duplicate_counts(
                        Path(root), stamps, selection, table, column, ops, context)
                    for table in sides}
        counted = self._run_keys_job(token, compute)

        def apply(state):
            rule = self._find(state, body["ruleId"])
            if rule["params"]["ops"] != ops:
                _fail("LD_SCAN_BUSY", "The key rule changed while the request ran")
            entries = {ids[table]: {"tableId": ids[table], "table": table,
                                    "columns": [column], "origin": "keyRule",
                                    "ruleId": rule["ruleId"], **counted[table]}
                       for table in sides}
            entries = {key_mod.decision_id(v): v for v in entries.values()}
            old = {tid: entry for tid, entry in state["duplicates"].items()
                   if entry["ruleId"] == rule["ruleId"]}
            if rule["state"] == "approved" and old == entries:
                return False  # re-approve with an identical outcome: no change
            decisions = getattr(self.app, "_large_duplicate_decisions", {}).get(scan_id, {})
            for table_id in set(old) | set(entries):
                if old.get(table_id) == entries.get(table_id):
                    continue  # same entry: its decision stays valid
                decisions.pop(table_id, None)
                state["duplicates"].pop(table_id, None)
                if table_id in entries:
                    state["duplicates"][table_id] = entries[table_id]
            rule["state"] = "approved"
            return True
        self._commit(scan_id, state, version, apply)
        with KEYS_LOCK:
            answer = self._answer(state, self._find(state, body["ruleId"]))
        self._json(HTTPStatus.OK, answer)

    def _post_keys_remove(self, body, token, sid):
        if set(body) != {"ruleId"} or not isinstance(body["ruleId"], str):
            _fail("INVALID_REQUEST", "Expected a ruleId")
        scan_id, _column = self._key_rule(sid, body["ruleId"])
        _result, _inputs, state, version = self._key_scan(token, sid, scan_id)
        # An empty job takes the session's job slot, so a remove cannot
        # interleave with key work, pass B or pass C of the same session.
        self._run_keys_job(token, lambda context: None)

        def apply(state):
            rule = self._find(state, body["ruleId"])
            self._drop_rule_duplicates(scan_id, state, rule["ruleId"])
            state["rules"].remove(rule)
            return True
        self._commit(scan_id, state, version, apply)
        self._json(HTTPStatus.OK, {"removed": True})
