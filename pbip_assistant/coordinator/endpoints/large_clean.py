"""Steps 5-8 of the local large-source workflow (feature 013).

`cards/start`, `cards/result` and `cards/decide` serve the pass-B key cards;
`rules/*` serves the closed rule catalogue once every card has a decision.
`problems` scopes the stated problems against the measured structure through
the closed structure package; the step-8 `clean/*` routes stay 501 until T120.
"""
from __future__ import annotations

import os
import secrets
import shutil
from copy import deepcopy
from http import HTTPStatus
from pathlib import Path
from urllib.parse import urlsplit

from pbip_assistant.errors import InputError
from pbip_assistant.coordinator.endpoints.large_keys import (
    KEYS_LOCK, LargeKeyEndpoints, approved_key_rules, close_key_state,
    effective_duplicate_keys, pass_b_key_rules, pass_c_key_rules,
    pending_key_rules)
from pbip_assistant.sources.assistant_problem_scope import (
    build_problem_scope, confirmed_joins, scope_payload)
from pbip_assistant.sources.stream.cards import pass_b
from pbip_assistant.sources.stream import (
    clean as clean_mod, grouping, library, rules as rule_mod)


_STYLES = {"A": (",", "."), "B": (".", ",")}


def fail(code, detail):
    raise InputError(code, "large", detail)


def _signature(decisions: dict) -> tuple:
    """Fingerprint of the duplicate-row decisions a card set was built on."""
    return tuple(sorted((table_id, entry["choice"])
                        for table_id, entry in decisions.items()))


def _identifier(prefix: str) -> str:
    return prefix + secrets.token_hex(8)


def close_clean_state(app, session_id) -> None:
    """Drop a session's card/rule/grouping state; called by close_session_state."""
    close_key_state(app, session_id)
    cards = getattr(app, "_large_cards", None)
    if cards:
        for scan_id in [scan_id for scan_id, entry in cards.items()
                        if entry["sid"] == session_id]:
            cards.pop(scan_id, None)
    rules = getattr(app, "_large_rules", None)
    if rules:
        for scan_id in [scan_id for scan_id, entry in rules.items()
                        if entry["sid"] == session_id]:
            rules.pop(scan_id, None)
    lookups = getattr(app, "_large_lookups", None)
    if lookups:
        for lookup_id in [lookup_id for lookup_id, entry in lookups.items()
                          if entry["sid"] == session_id]:
            lookups.pop(lookup_id, None)
    problems = getattr(app, "_large_problems", None)
    if problems:
        for scan_id in [scan_id for scan_id, entry in problems.items()
                        if entry["sid"] == session_id]:
            problems.pop(scan_id, None)
    destinations = getattr(app, "_large_destinations", None)
    if destinations:
        destinations.pop(session_id, None)
    cleans = getattr(app, "_large_cleans", None)
    if cleans:
        for job_id in [job_id for job_id, entry in cleans.items()
                       if entry["sid"] == session_id]:
            cleans.pop(job_id, None)


def remember_clean_destination(app, session_id, path) -> None:
    """Remember the session's clean destination after the LD-R08 checks —
    the same checks `clean/pick-destination` and `clean/start` run."""
    store = getattr(app, "preparation", None)
    picked = getattr(store, "_picked_folders", {}) if store else {}
    source = picked.get(session_id)
    if not source:
        fail("LD_DEST_INVALID", "The session has no picked source folder")
    resolved = clean_mod.check_destination(Path(path), Path(source))
    destinations = getattr(app, "_large_destinations", None)
    if destinations is None:
        destinations = {}
        app._large_destinations = destinations
    destinations[session_id] = str(resolved)


def large_problems_state(app, session_id, scan_id) -> dict:
    """Stored problems, `usedColumns` and the approved rules of one scan.

    Pass C reads this to bound the clean job; an absent entry returns empty
    lists rather than an error.
    """
    entry = getattr(app, "_large_problems", {}).get(scan_id)
    if entry is not None and entry.get("sid") != session_id:
        entry = None
    state = getattr(app, "_large_rules", {}).get(scan_id)
    approved = []
    if state is not None and state.get("sid") == session_id:
        approved = [rule for rule in state.get("rules", [])
                    if rule.get("state") == "approved"]
    return {"problems": list((entry or {}).get("problems") or []),
            "usedColumns": list((entry or {}).get("usedColumns") or []),
            "rules": approved}


def clean_write_state(app, token, sid, scan_id) -> dict | None:
    """Read-only view of the session's clean write for `scan_id`.

    Returns ``{"destination", "cleanId", "stale"}`` for the step-9 gate, or
    ``None`` when the scan's most recent completed pass C is not a write
    (none yet, or a later check-mode run superseded it).  `stale`
    recomputes the exact signature comparison `clean/result` performs.
    """
    found = None
    for job_id, entry in getattr(app, "_large_cleans", {}).items():
        if entry["sid"] != sid or entry["scanId"] != scan_id:
            continue
        try:
            result = app.large_jobs.result(token, job_id)
        except InputError:
            continue  # still running, cancelled, or evicted by a newer pass C
        found = (entry, result)  # dict order ⇒ the last is most recent
    if found is None or found[1].get("mode") != "write":
        return None
    entry, result = found
    stale = True
    try:
        from pbip_assistant.coordinator.endpoints.large import large_scan_state
        _, _, decisions = large_scan_state(app, sid, scan_id)
        cards = getattr(app, "_large_cards", {}).get(scan_id) or {}
        decided = dict(cards.get("decisions") or {})
        rules = ((getattr(app, "_large_rules", {}).get(scan_id) or {})
                 .get("rules") or [])
        problems = getattr(app, "_large_problems", {}).get(scan_id) or {}
        current = {"rulesHash": rule_mod.rules_hash(
                       rules, decisions, decided,
                       approved_key_rules(app, sid, scan_id)),
                   "problemIds": sorted(
                       item["problemId"]
                       for item in problems.get("problems") or [])}
        stale = current != entry["signature"]
    except InputError:
        pass
    return {"destination": getattr(app, "_large_destinations", {}).get(sid),
            "cleanId": result.get("cleanId"), "stale": stale}


class LargeCleanEndpoints(LargeKeyEndpoints):
    """Steps 5-7 routes; the step 8 `clean/*` routes stay 501."""

    CARDS_ROUTES = {"/api/large/cards/start", "/api/large/cards/result",
                    "/api/large/cards/decide"}
    RULES_ROUTES = {"/api/large/number-style/get", "/api/large/number-style/set",
                    "/api/large/rules/group-apply", "/api/large/rules/group-approve",
                    "/api/large/rules/propose", "/api/large/rules/edit",
                    "/api/large/rules/approve", "/api/large/rules/remove",
                    "/api/large/rules/reorder", "/api/large/rules/list",
                    "/api/large/rules/lookup"}
    GROUPING_ROUTES = {"/api/large/grouping/disclosure", "/api/large/grouping/propose",
                       "/api/large/grouping/review", "/api/large/grouping/approve"}
    PROBLEMS_ROUTE = "/api/large/problems"
    CLEAN_ROUTES = {"/api/large/clean/pick-destination", "/api/large/clean/start",
                    "/api/large/clean/result"}

    def _post_large_clean_pending(self):
        body = self._read_json(512 * 1024)
        route = urlsplit(self.path).path
        if route not in self.CARDS_ROUTES | self.RULES_ROUTES | self.GROUPING_ROUTES \
                | self.CLEAN_ROUTES | self.KEYS_ROUTES | {self.PROBLEMS_ROUTE}:
            self._large_error("NOT_IMPLEMENTED", "This large-data step is not implemented",
                              status=HTTPStatus.NOT_IMPLEMENTED)
            return
        token = self.headers.get("X-Local-Token", "")
        sid = self.app.runtime.sessions.authenticate(token, touch=False).session_id
        try:
            if not isinstance(body, dict):
                fail("INVALID_REQUEST", "Expected a JSON object")
            if route == "/api/large/cards/start":
                self._post_cards_start(body, token, sid)
            elif route == "/api/large/cards/result":
                self._post_cards_result(body, token, sid)
            elif route == "/api/large/cards/decide":
                self._post_cards_decide(body, token, sid)
            elif route == self.PROBLEMS_ROUTE:
                self._post_problems(body, token, sid)
            elif route == "/api/large/clean/pick-destination":
                self._post_clean_pick(body, token, sid)
            elif route == "/api/large/clean/start":
                self._post_clean_start(body, token, sid)
            elif route == "/api/large/clean/result":
                self._post_clean_result(body, token, sid)
            elif route in self.KEYS_ROUTES:
                self._post_keys(route, body, token, sid)
            elif route in self.GROUPING_ROUTES:
                self._post_grouping(route, body, token, sid)
            else:
                self._post_rules(route, body, token, sid)
        except InputError as exc:
            self._large_error(exc.code, exc.detail)

    # -- shared state ---------------------------------------------------------

    def _scan_state(self, sid, scan_id):
        from pbip_assistant.coordinator.endpoints.large import large_scan_state
        return large_scan_state(self.app, sid, scan_id)

    def _value_counts(self, sid, scan_id):
        from pbip_assistant.coordinator.endpoints.large import large_value_counts
        return large_value_counts(self.app, sid, scan_id) or {}

    def _library_dir(self):
        directory = getattr(self.app, "large_library_dir", None)
        if directory is None:
            base = os.environ.get("LOCALAPPDATA") or str(Path.home())
            directory = Path(base) / "LocalDataCopilot" / "large-library"
        return Path(directory)

    def _rules_state(self, sid, scan_id):
        """The scan's rule list; dropped when duplicate decisions changed."""
        saved, inputs, decisions = self._scan_state(sid, scan_id)
        store = getattr(self.app, "_large_rules", None)
        if store is None:
            store = {}
            self.app._large_rules = store
        signature = _signature(decisions)
        state = store.get(scan_id)
        if state is None or state["sid"] != sid or state["signature"] != signature:
            store[scan_id] = state = {"sid": sid, "signature": signature,
                                      "rules": [], "listed": False}
            lookups = getattr(self.app, "_large_lookups", None)
            if lookups:
                for lookup_id in [key for key, entry in lookups.items()
                                  if entry["scanId"] == scan_id]:
                    lookups.pop(lookup_id, None)
            self._drop_problems(scan_id)
        return saved, inputs, decisions, state

    def _drop_problems(self, scan_id):
        """A rule change voids stored problems: the payload depends on them."""
        getattr(self.app, "_large_problems", {}).pop(scan_id, None)

    def _cards_ready(self, token, sid, scan_id):
        """Step-6 gate: pass B done and every card decided, else pending."""
        entry = getattr(self.app, "_large_cards", {}).get(scan_id)
        if not entry or entry["sid"] != sid:
            fail("LD_CARDS_PENDING", "Run the key cards step first")
        _, _, decisions = self._scan_state(sid, scan_id)
        if _signature(decisions) != entry["signature"]:
            fail("LD_CARDS_PENDING", "The key cards predate the current decisions")
        try:
            result = self.app.large_jobs.result(token, entry["jobId"])
        except InputError:
            fail("LD_CARDS_PENDING", "The key cards job is not done")
        decided = entry["decisions"]
        if any(card["cardId"] not in decided for card in result["cards"]):
            fail("LD_CARDS_PENDING", "A key card still has no decision")
        return decided

    def _column_counts(self, result, counts_all, table, column):
        """Retained counts for one column of the scan, or None."""
        table_id = next((entry["tableId"] for entry in result["dataModel"]["tables"]
                         if entry.get("name") == table), None)
        if table_id is None:
            return None
        return (counts_all.get(table_id) or {}).get(column)

    def _column_kind(self, result, table, column):
        entry = next((item for item in result["dataProfile"]["tables"]
                      if item.get("name") == table), None)
        col = next((c for c in (entry or {}).get("columns", [])
                    if c.get("name") == column), None)
        return (col or {}).get("kind"), col

    def _check_table_column(self, result, table, column):
        """LD_RULE_INVALID when the names are not part of this scan."""
        if not any(entry.get("name") == table
                   for entry in result["dataModel"]["tables"]):
            rule_mod.rule_invalid("Unknown table for this scan")
        kind, col = self._column_kind(result, table, column)
        if col is None:
            rule_mod.rule_invalid("Unknown column for this table")
        return kind

    def _find_rule(self, sid, rule_id):
        """(scan_id, state, rule) for a rule of this session."""
        for scan_id, state in getattr(self.app, "_large_rules", {}).items():
            if state["sid"] != sid:
                continue
            for rule in state["rules"]:
                if rule["ruleId"] == rule_id:
                    return scan_id, state, rule
        fail("LD_JOB_UNKNOWN", "Unknown rule for this session")

    # -- cards ----------------------------------------------------------------

    def _post_cards_start(self, body, token, sid):
        if set(body) != {"scanId"} or not isinstance(body["scanId"], str):
            fail("INVALID_REQUEST", "Expected a scanId")
        scan_id = body["scanId"]
        saved, inputs, decisions = self._scan_state(sid, scan_id)
        result = self.app.large_jobs.result(token, saved[1])
        retained = self._value_counts(sid, scan_id)
        # Key rules, key-rule duplicates, decisions and the new card entry are
        # read and registered as one step against key commits (017, H03/H04).
        with KEYS_LOCK:
            if pending_key_rules(self.app, sid, scan_id):
                fail("LD_KEY_RULES_PENDING", "A key rule is still proposed")
            duplicates = effective_duplicate_keys(self.app, sid, scan_id, result)
            from pbip_assistant.sources.stream.keys import decision_id
            if any(decision_id(entry) not in decisions for entry in duplicates):
                fail("LD_DUPLICATE_PENDING", "A duplicate-row decision is still pending")
            _, root, selection_copy, stamps = inputs
            snapshot = {table_id: dict(entry) for table_id, entry in decisions.items()}
            key_rules = pass_b_key_rules(self.app, sid, scan_id, result, retained)
            passed = {**result, "duplicateKeys": duplicates}

            def worker(context):
                return pass_b(deepcopy(selection_copy), Path(root), deepcopy(stamps),
                              passed, snapshot, context, scan_id, key_rules)

            job_id = self.app.large_jobs.start(token, worker, kind="evidence")
            cards = getattr(self.app, "_large_cards", None)
            if cards is None:
                cards = {}
                self.app._large_cards = cards
            cards[scan_id] = {"sid": sid, "jobId": job_id, "scanId": scan_id,
                              "signature": _signature(decisions), "decisions": {}}
        # A fresh pass B voids the rules and pending groupings of this scan.
        getattr(self.app, "_large_rules", {}).pop(scan_id, None)
        self._drop_problems(scan_id)
        for lookup_id in [key for key, entry in
                          getattr(self.app, "_large_lookups", {}).items()
                          if entry["scanId"] == scan_id]:
            self.app._large_lookups.pop(lookup_id, None)
        self._json(HTTPStatus.OK, {"jobId": job_id})

    def _card_entry(self, sid, scan_id):
        entry = getattr(self.app, "_large_cards", {}).get(scan_id)
        if not entry or entry["sid"] != sid:
            fail("LD_JOB_UNKNOWN", "Unknown card set for this session")
        _, _, decisions = self._scan_state(sid, scan_id)
        if _signature(decisions) != entry["signature"]:
            fail("LD_JOB_UNKNOWN", "Cards predate the current duplicate decisions")
        return entry

    def _post_cards_result(self, body, token, sid):
        if set(body) != {"jobId"} or not isinstance(body["jobId"], str):
            fail("INVALID_REQUEST", "Expected a jobId")
        job_id = body["jobId"]
        entry = next((item for item in getattr(self.app, "_large_cards", {}).values()
                      if item["sid"] == sid and item["jobId"] == job_id), None)
        if entry is None:
            fail("LD_JOB_UNKNOWN", "Unknown card job for this session")
        _, _, decisions = self._scan_state(sid, entry["scanId"])
        if _signature(decisions) != entry["signature"]:
            fail("LD_JOB_UNKNOWN", "Cards predate the current duplicate decisions")
        result = self.app.large_jobs.result(token, job_id)
        decided = entry["decisions"]
        merged = [dict(card, decision=decided.get(card["cardId"]))
                  for card in result["cards"]]
        self._json(HTTPStatus.OK, {"cards": merged, "passB": result["passB"],
                                   "relationships": result.get("relationships", [])})

    def _post_cards_decide(self, body, token, sid):
        if (set(body) != {"scanId", "cardId", "choice"}
                or not isinstance(body["scanId"], str)
                or not isinstance(body["cardId"], str)
                or body["choice"] not in {"na", "drop", "keep"}):
            fail("INVALID_REQUEST", "Expected scanId, cardId and a valid choice")
        entry = self._card_entry(sid, body["scanId"])
        result = self.app.large_jobs.result(token, entry["jobId"])
        card = next((card for card in result["cards"]
                     if card["cardId"] == body["cardId"]), None)
        if card is None:
            fail("LD_JOB_UNKNOWN", "Unknown card for this scan")
        entry["decisions"][body["cardId"]] = body["choice"]
        self._json(HTTPStatus.OK, {**card, "decision": body["choice"]})

    # -- rules -----------------------------------------------------------------

    @staticmethod
    def _number_styles(result, inputs):
        styles = {}
        for finding in result["dataProfile"].get("findings", []):
            style = (finding.get("numberEvidence") or {}).get("style")
            if style:
                styles[finding["tableName"], finding["column"]] = style
        delimiters = sorted({f["reading"]["delimiter"] for f in inputs[2]["files"]
                             if f["reading"].get("delimiter")})
        values = list(styles.values())
        evidence = {"columnsDotThousands": values.count("B"),
                    "columnsCommaThousands": values.count("A"),
                    "columnsConflict": values.count("conflict"), "csvDelimiters": delimiters}
        proven = {"A", "B"}.intersection(values)
        refill = next(iter(proven)) if len(proven) == 1 else (
            "B" if not proven and delimiters == [";"] else None)
        t, d = _STYLES.get(refill, (None, None))
        return styles, dict(thousands=t, decimal=d, source="evidence" if d else None,
                            evidence=evidence)

    def _style(self, state, result, inputs):
        styles, suggestion = self._number_styles(result, inputs)
        return styles, state.get("style", suggestion)

    def _post_style(self, body, token, sid, *, update):
        fields = {"scanId", "thousands", "decimal"} if update else {"scanId"}
        if set(body) != fields or not isinstance(body["scanId"], str):
            fail("INVALID_REQUEST", "Invalid number settings")
        scan = body["scanId"]
        saved, inputs, _, state = self._rules_state(sid, scan)
        result = self.app.large_jobs.result(token, saved[1])
        _, style = self._style(state, result, inputs)
        if not update:
            return self._json(HTTPStatus.OK, style)
        t, d = body["thousands"], body["decimal"]
        rule_mod.validate_style(t, d)
        revised = dict(style, source="user", thousands=t, decimal=d)
        reset = []
        if (style["thousands"], style["decimal"]) != (t, d):
            for rule in state["rules"]:
                if rule["kind"] == "number_normalise" and rule["params"].get("separatorSource") == "set":
                    new = deepcopy(rule)
                    new["params"].update(thousands=t, decimal=d)
                    new["params"].pop("unitColumn", None)
                    self._refresh(new, result, state, sid, scan)
                    reset.append((rule, new))
        for rule, new in reset:
            rule.update(new)
        state["style"] = revised
        if reset:
            self._drop_problems(scan)
        self._json(HTTPStatus.OK, dict(revised, rulesReset=[r["ruleId"] for r, _ in reset]))

    @staticmethod
    def _column_free(result, rules, table, name, exclude=None):
        names = {c["name"].casefold() for t in result["dataProfile"]["tables"]
                 if t["name"] == table for c in t["columns"]}
        for rule in rules:
            if rule["table"] != table or rule["ruleId"] == exclude:
                continue
            p = rule["params"]
            names.update(c.casefold() for c in p.get("columns", []))
            if p.get("unitColumn"):
                names.add((p["column"] + "_don_vi").casefold())
        return name.casefold() not in names

    def _refresh(self, rule, result, state, sid, scan):
        p, kind, table = rule["params"], rule["kind"], rule["table"]
        col = p.get("column") or p["keys"][0]
        counts = self._column_counts(result, self._value_counts(sid, scan), table, col)
        rule["state"] = "proposed"
        rule["needs"] = rule_mod.needs_of(rule)
        if counts is None and kind in ("number_normalise", "text_clean"):
            from pbip_assistant.sources.stream.keys import KeySource
            _, root, selection, stamps = self._scan_state(sid, scan)[1]
            source = KeySource(Path(root), stamps, selection, {}, {})
            try:
                rule["preview"] = rule_mod.preview(rule, source.open([table], col)[table])
            finally:
                source.close()
        else:
            rule["preview"] = rule_mod.preview(rule, counts)
        if kind == "number_normalise" and p.get("unitColumn"):
            if not self._column_free(result, state["rules"], table, col + "_don_vi", rule["ruleId"]):
                rule["needs"].append("unitColumnName")
        if kind == "lookup_column" and p.get("lookup") is not None:
            total = sum((counts or {}).values())
            hits = sum(v for k,v in (counts or {}).items() if k in p["lookup"])
            rule["preview"] = dict(assignedRows=hits, unassignedRows=total-hits, rowsChanged=hits, examples=[])

    def _make_clean_rule(self, kind, table, col, result, inputs, state, sid, scan, origin):
        col_kind = self._check_table_column(result, table, col)
        tid = next(t["tableId"] for t in result["dataModel"]["tables"] if t["name"] == table)
        if kind == "text_clean":
            if col_kind != "text" or col in clean_mod._key_columns(result["dataModel"]).get(tid, ()):
                rule_mod.rule_invalid("Only a non-key text column may be cleaned here")
            params = {"column": col}
        else:
            if col_kind not in ("number", "text", "mixed"):
                rule_mod.rule_invalid("Incompatible number column")
            styles, style = self._style(state, result, inputs)
            proof = _STYLES.get(styles.get((table, col)))
            pair = (style["thousands"], style["decimal"])
            t, d = proof or pair
            params = dict(column=col, thousands=t, decimal=d,
                          separatorSource="evidence" if proof else "set")
        rule = rule_mod.new_rule(_identifier("rule_"), len(state["rules"])+1, table, kind,
                                 params, origin, None, None)
        self._refresh(rule, result, state, sid, scan)
        if kind == "number_normalise" and proof and pair[1] and proof != pair:
            rule["differsFromSet"] = True
        return rule

    def _matching_columns(self, result, table, column):
        key = library._rule_column({"params":{"column":column}})
        for other in result["dataProfile"]["tables"]:
            if other["name"] == table:
                continue
            matches = [c for c in other["columns"] if library._rule_column(
                {"params":{"column":c["name"]}}) == key]
            if matches:
                chosen = next((c for c in matches if c["name"] == column), None)
                yield other["name"], chosen or (matches[0] if len(matches) == 1 else None)

    def _siblings(self, rule, result, inputs, state, sid, scan):
        kind = rule["kind"]
        counts_all = self._value_counts(sid, scan)
        for table, column in self._matching_columns(result, rule["table"], rule["params"]["column"]):
            reason, new = None, None
            col = column and column["name"]
            if not column or (kind in ("text_clean","replace_values") and column["kind"] != "text"):
                reason = "kind"
            elif any(x["table"] == table and x["kind"] == kind and
                     x["params"].get("column") == col for x in state["rules"]):
                reason = "exists"
            elif kind in ("text_clean", "number_normalise"):
                try:
                    new = self._make_clean_rule(kind, table, col, result, inputs, state, sid, scan, "manual")
                    if "separators" in new["needs"]:
                        reason = "evidence"
                except InputError as exc:
                    if exc.code != "LD_RULE_INVALID":
                        raise
                    reason = "kind"
            else:
                counts = self._column_counts(result, counts_all, table, col)
                evidence = None
                if kind == "replace_values":
                    mapping = {k:v for k,v in rule["params"]["map"].items() if k in (counts or {})}
                    params = dict(column=col, map=mapping)
                    if not mapping:
                        reason = "evidence"
                else:
                    proof = next((f["dateEvidence"] for f in result["dataProfile"]["findings"]
                                  if f.get("tableName") == table and f.get("column") == col
                                  and f.get("dateEvidence")), None)
                    if proof:
                        params, _, evidence = rule_mod.propose_date(col, proof)
                        params["target"] = rule["params"].get("target")
                    else:
                        reason = "evidence"
                if not reason:
                    new = rule_mod.new_rule(_identifier("rule_"), 0, table, kind, params,
                                             "manual", evidence, counts)
            entry = dict(table=table, applicable=not reason, reason=reason)
            if not reason:
                preview = dict(new["preview"])
                preview["examples"] = [
                    {"from": p.get("from",p.get("before")), "to": p.get("to",p.get("after"))}
                    for p in preview.get("examples",[])[:3]]
                entry.update(proposal=new["params"], preview=preview)
            yield entry, new

    def _present(self, rule, result, inputs, state, sid, scan):
        if rule["kind"] not in ("number_normalise","text_clean","date_normalise","replace_values"):
            return rule
        return dict(rule, sameName=[x for x,_ in self._siblings(rule, result, inputs, state, sid, scan)])

    def _rule_context(self, sid, token, rule_id):
        if not isinstance(rule_id, str):
            fail("INVALID_REQUEST", "Expected ruleId")
        scan, state, rule = self._find_rule(sid, rule_id)
        saved, inputs, _, active = self._rules_state(sid, scan)
        if active is not state:
            fail("LD_JOB_UNKNOWN", "Stale rule")
        self._cards_ready(token, sid, scan)
        return scan, state, rule, self.app.large_jobs.result(token, saved[1]), inputs

    def _custom(self, rule, changes, result, state, sid, scan):
        if not isinstance(changes, dict):
            rule_mod.rule_invalid("Expected params")
        if not changes:
            # A parameter-preserving edit reopens the rule for review (013).
            self._refresh(rule, result, state, sid, scan)
            return
        p, kind = rule["params"], rule["kind"]
        if "column" in changes and changes["column"] != p.get("column"):
            rule_mod.rule_invalid("The selected column is fixed")
        if kind == "lookup_column" and p.get("lookup") is not None:
            mapping = changes.get("lookup")
            if set(changes) != {"lookup"} or not isinstance(mapping, dict) or any(
                    key not in rule["lookupSources"] or not isinstance(val,str) or not 1 <= len(val) <= 100
                    for key,val in mapping.items()):
                rule_mod.rule_invalid("Invalid reviewed lookup")
            for value in rule["lookupSources"]:
                if mapping.get(value) != p["lookup"].get(value):
                    rule["lookupSources"][value] = "user" if value in mapping else None
        if kind == "lookup_column" and p.get("lookup") is None:
            rule_mod.rule_invalid("Create a new validated source lookup instead")
        if kind == "number_normalise" and "separatorSource" in changes and not (
                "thousands" in changes and "decimal" in changes):
            rule_mod.rule_invalid("Choose both separators")
        p.update(changes)
        if kind == "number_normalise" and ("decimal" in changes or "thousands" in changes):
            p["separatorSource"] = "column"
            rule.pop("differsFromSet", None)
            if "unitColumn" not in changes:
                p.pop("unitColumn", None)
        counts = self._column_counts(result, self._value_counts(sid, scan), rule["table"], p.get("column"))
        rule_mod.validate_params(kind, p, counts)
        self._refresh(rule, result, state, sid, scan)

    def _post_group_apply(self, body, token, sid):
        if set(body) != {"ruleId","tables"} or not isinstance(body["tables"], list) or not body["tables"]:
            fail("INVALID_REQUEST", "Choose sibling tables")
        scan,state,rule,result,inputs = self._rule_context(sid,token,body["ruleId"])
        if rule.get("groupId") or rule["kind"] == "lookup_column":
            rule_mod.rule_invalid("Cannot group this rule")
        options = {x["table"]:(x,other) for x,other in self._siblings(rule,result,inputs,state,sid,scan)}
        additions = []
        for entry in body["tables"]:
            if not isinstance(entry,dict) or not isinstance(entry.get("table"),str):
                rule_mod.rule_invalid("Invalid group member")
            option,other = options.pop(entry["table"],(None,None))
            choice = entry.get("choice")
            if not option or choice not in ("keep","proposal","custom"):
                rule_mod.rule_invalid("Unknown or repeated table")
            if choice == "keep":
                if set(entry) != {"table","choice"}:
                    rule_mod.rule_invalid("Unexpected parameters for skipped table")
                continue
            if not option["applicable"]:
                rule_mod.rule_invalid("Incompatible column")
            if set(entry) - {"table","choice","params"} or (choice != "custom" and "params" in entry):
                rule_mod.rule_invalid("Unexpected group options")
            if choice == "custom":
                if not entry.get("params"):
                    rule_mod.rule_invalid("Missing custom options")
                self._custom(other,entry.get("params"),result,state,sid,scan)
            other["order"] = len(state["rules"]) + len(additions) + 1
            additions.append(other)
        group = _identifier("grp_") if additions else None
        if additions:
            for item in [rule] + additions:
                item.update(groupId=group, state="proposed")
            state["rules"].extend(additions)
            self._drop_problems(scan)
        self._json(HTTPStatus.OK, {"groupId": group, "rules": [rule]+additions})

    def _post_group_approve(self, body, token, sid):
        group = body.get("groupId")
        if set(body) != {"groupId"} or not isinstance(group,str) or not group:
            fail("INVALID_REQUEST","Expected groupId")
        for scan,state in getattr(self.app,"_large_rules",{}).items():
            if state["sid"] != sid:
                continue
            members = [r for r in state["rules"] if r.get("groupId") == group]
            if members:
                self._rule_context(sid,token,members[0]["ruleId"])
                if any(r["needs"] for r in members):
                    fail("LD_RULE_INCOMPLETE", "A group member needs parameters")
                for item in members:
                    library.append_rule(self._library_dir(), item)
                for item in members:
                    item["state"] = "approved"
                self._drop_problems(scan)
                return self._json(HTTPStatus.OK, {"rules":members,"groupId":group})
        fail("LD_JOB_UNKNOWN","Unknown rule group")

    def _post_rules(self, route, body, token, sid):
        if route.startswith("/api/large/number-style/"):
            return self._post_style(body, token, sid, update=route.endswith("/set"))
        handlers = {
            "/api/large/rules/group-apply": self._post_group_apply,
            "/api/large/rules/group-approve": self._post_group_approve,
            "/api/large/rules/propose": self._post_rules_propose,
            "/api/large/rules/edit": self._post_rules_edit,
            "/api/large/rules/approve": self._post_rules_approve,
            "/api/large/rules/remove": self._post_rules_remove,
            "/api/large/rules/reorder": self._post_rules_reorder,
            "/api/large/rules/list": self._post_rules_list,
            "/api/large/rules/lookup": self._post_rules_lookup,
        }
        handlers[route](body, token, sid)

    def _post_rules_lookup(self, body, token, sid):
        if set(body) != {"scanId", "table", "keys", "from", "columns"} \
                or not isinstance(body["scanId"], str) \
                or not isinstance(body["table"], str) \
                or not isinstance(body["from"], str):
            fail("INVALID_REQUEST", "Expected scanId, table, keys, from and columns")
        scan_id = body["scanId"]
        saved, inputs, decisions, state = self._rules_state(sid, scan_id)
        self._cards_ready(token, sid, scan_id)
        result = self.app.large_jobs.result(token, saved[1])
        params = {"keys": body["keys"], "from": body["from"],
                  "columns": body["columns"]}
        rule_mod.validate_params("lookup_column", params)
        table, keys, from_name, columns = \
            body["table"], params["keys"], params["from"], params["columns"]
        names = {entry.get("name") for entry in result["dataModel"]["tables"]}
        if table not in names or from_name not in names:
            rule_mod.rule_invalid("The lookup tables must belong to this scan")
        profile_columns = {entry.get("name"):
                           {column.get("name") for column in entry.get("columns", [])}
                           for entry in result["dataProfile"]["tables"]}
        target_columns = profile_columns.get(table) or set()
        source_columns = profile_columns.get(from_name) or set()
        if not set(keys) <= target_columns or not set(keys) <= source_columns:
            rule_mod.rule_invalid("A lookup key must be a column of both tables")
        if not set(columns) <= source_columns:
            rule_mod.rule_invalid("A lookup column is not part of the from table")
        if (set(columns) & set(keys) or set(columns) & target_columns
                or len(set(c.casefold() for c in columns)) != len(columns)):
            rule_mod.rule_invalid("New columns must not collide with existing ones")
        _, root, selection_copy, stamps = inputs
        file = next((item for item in selection_copy["files"]
                     if item["tableName"] == from_name), None)
        record = stamps.get(file["fileId"]) if file else None
        if file is None or record is None:
            fail("LD_JOB_UNKNOWN", "The lookup source is not part of this scan")
        from pbip_assistant.sources.stream.scan import _stamp
        path = Path(root) / record["relative"]
        if _stamp(path) != record["stamp"]:
            fail("LD_SOURCE_CHANGED", "Source changed before the lookup read")
        rule_mod.check_lookup_unique(path, file["reading"], keys)
        if any(not self._column_free(result, state["rules"], table, c) for c in columns):
            rule_mod.rule_invalid("A rule already creates one of these columns")
        rule = rule_mod.new_rule(_identifier("rule_"), len(state["rules"]) + 1,
                                 table, "lookup_column", params, "manual", None,
                                 None)
        state["rules"].append(rule)
        self._drop_problems(scan_id)
        self._json(HTTPStatus.OK, rule)

    def _unsupported(self, table, column, code, rows):
        """Ledger line + response for a finding the catalogue cannot express."""
        library.append_need(self._library_dir(),
                            table=table, column=column, code=code, rows=rows)
        return {"state": "unsupported",
                "need": {"table": table, "column": column, "code": code,
                         "rows": rows}}

    def _post_rules_propose(self, body, token, sid):
        if not isinstance(body.get("scanId"), str):
            fail("INVALID_REQUEST", "Expected a scanId")
        scan_id = body["scanId"]
        saved, inputs, decisions, state = self._rules_state(sid, scan_id)
        self._cards_ready(token, sid, scan_id)
        result = self.app.large_jobs.result(token, saved[1])
        counts_all = self._value_counts(sid, scan_id)
        findings = result["dataProfile"].get("findings") or []
        if "findingId" in body:
            if set(body) != {"scanId", "findingId"} \
                    or not isinstance(body["findingId"], str):
                fail("INVALID_REQUEST", "Expected scanId and findingId")
            finding = next((item for item in findings
                            if item.get("id") == body["findingId"]), None)
            if finding is None:
                fail("LD_JOB_UNKNOWN", "Unknown finding for this scan")
            table, column = finding.get("tableName"), finding.get("column")
            code = finding.get("code")
            if code == "DQ_NUMBER_AS_TEXT":
                if any(r["kind"] == "number_normalise" and r["table"] == table
                       and r["params"]["column"] == column for r in state["rules"]):
                    rule_mod.rule_invalid("This number column already has a rule")
                rule = self._make_clean_rule("number_normalise", table, column, result, inputs,
                                             state, sid, scan_id, "finding")
            elif code == "DQ_DATE_AS_TEXT":
                kind = "date_normalise"
                params, needs, evidence = rule_mod.propose_date(
                    column, finding.get("dateEvidence"))
                counts = self._column_counts(result, counts_all, table, column)
            elif code == "DQ_CASE_WHITESPACE_VARIANT":
                kind = "replace_values"
                counts = self._column_counts(result, counts_all, table, column)
                if counts is None:
                    self._json(HTTPStatus.OK, self._unsupported(
                        table, column, code, finding.get("count") or 0))
                    return
                params = {"column": column,
                          "map": rule_mod.propose_replace_map(counts)}
                needs, evidence = [], None
            else:
                self._json(HTTPStatus.OK, self._unsupported(
                    table, column, code, finding.get("count") or 0))
                return
            if code != "DQ_NUMBER_AS_TEXT":
                rule = rule_mod.new_rule(_identifier("rule_"), len(state["rules"]) + 1,
                                     table, kind, params, "finding", evidence,
                                     counts)
        else:
            if set(body) != {"scanId", "table", "column", "kind"}:
                fail("INVALID_REQUEST", "Expected scanId, table, column and kind")
            table, column, kind = body["table"], body["column"], body["kind"]
            if not isinstance(table, str) or not isinstance(column, str):
                fail("INVALID_REQUEST", "Expected table and column names")
            if kind in ("number_normalise","text_clean"):
                rule = self._make_clean_rule(kind, table, column, result, inputs, state,
                                             sid, scan_id, "manual")
                if any(x["table"] == table and x["kind"] == kind and x["params"].get("column") == column
                       for x in state["rules"]):
                    rule_mod.rule_invalid("There is already a rule for this column")
                state["rules"].append(rule)
                self._drop_problems(scan_id)
                return self._json(HTTPStatus.OK, self._present(rule,result,inputs,state,sid,scan_id))
            if kind not in ("date_normalise", "replace_values"):
                rule_mod.rule_invalid("kind must be date_normalise or replace_values")
            column_kind = self._check_table_column(result, table, column)
            counts = self._column_counts(result, counts_all, table, column)
            if kind == "date_normalise":
                finding = next((item for item in findings
                                if item.get("tableName") == table
                                and item.get("column") == column
                                and item.get("dateEvidence")), None)
                if finding is None:
                    rule_mod.rule_invalid("The column has no date finding")
                params, needs, evidence = rule_mod.propose_date(
                    column, finding["dateEvidence"])
            else:
                if column_kind != "text":
                    rule_mod.rule_invalid("replace_values needs a text column")
                if counts is None:
                    _kind, col = self._column_kind(result, table, column)
                    self._json(HTTPStatus.OK, self._unsupported(
                        table, column, kind, (col or {}).get("filled") or 0))
                    return
                params = {"column": column,
                          "map": rule_mod.propose_replace_map(counts)}
                needs, evidence = [], None
            rule = rule_mod.new_rule(_identifier("rule_"), len(state["rules"]) + 1,
                                     table, kind, params, "manual", evidence,
                                     counts)
        state["rules"].append(rule)
        self._drop_problems(scan_id)
        self._json(HTTPStatus.OK, self._present(rule,result,inputs,state,sid,scan_id))

    def _post_rules_list(self, body, token, sid):
        if set(body) != {"scanId"} or not isinstance(body["scanId"], str):
            fail("INVALID_REQUEST", "Expected a scanId")
        scan_id = body["scanId"]
        saved, inputs, decisions, state = self._rules_state(sid, scan_id)
        decided = self._cards_ready(token, sid, scan_id)
        result = self.app.large_jobs.result(token, saved[1])
        counts_all = self._value_counts(sid, scan_id)
        if not state["listed"]:
            state["listed"] = True
            scan_columns = {entry.get("name"): [c.get("name") for c in
                                                entry.get("columns", [])]
                            for entry in result["dataProfile"]["tables"]}

            def getter(table, column):
                return self._column_counts(result, counts_all, table, column)

            for spec in library.matching_replace_rules(
                    self._library_dir(), scan_columns, getter):
                if any(rule["table"] == spec["table"] and rule["kind"] == "replace_values"
                       and (rule["params"] or {}).get("column") == spec["column"]
                       for rule in state["rules"]):
                    continue
                counts = getter(spec["table"], spec["column"])
                rule = rule_mod.new_rule(
                    _identifier("rule_"), len(state["rules"]) + 1, spec["table"],
                    "replace_values",
                    {"column": spec["column"], "map": spec["map"]},
                    "library", None, counts)
                state["rules"].append(rule)
                self._drop_problems(scan_id)
        self._json(HTTPStatus.OK, {
            "rules": [self._present(r,result,inputs,state,sid,scan_id) for r in state["rules"]],
            "rulesHash": rule_mod.rules_hash(
                state["rules"], decisions, decided,
                approved_key_rules(self.app, sid, scan_id))})

    def _scoped(self, body, token, sid, *, editing):
        fields = {"ruleId", "params"} if editing else {"ruleId"}
        if set(body) not in (fields, fields | {"scope"}):
            fail("INVALID_REQUEST", "Unexpected parameters")
        scan,state,rule,result,inputs = self._rule_context(sid,token,body["ruleId"])
        group, scope = rule.get("groupId"), body.get("scope")
        if group and scope not in ("rule","group"):
            fail("LD_GROUP_SCOPE_REQUIRED", "Choose this rule or the group")
        if scope not in (None,"rule","group") or (scope == "group" and not group):
            fail("INVALID_REQUEST", "Invalid scope")
        targets = [r for r in state["rules"] if r.get("groupId")==group] if scope=="group" else [rule]
        return scan,state,targets,result

    def _post_rules_edit(self, body, token, sid):
        scan,state,targets,result = self._scoped(body,token,sid,editing=True)
        if body.get("scope") == "group" and (not isinstance(body["params"],dict)
                                             or {"map","column"} & set(body["params"])):
            rule_mod.rule_invalid("Group edits need shared parameters")
        revised = deepcopy(targets)
        for item in revised:
            if body.get("scope") == "rule" and item.get("groupId"):
                item["groupId"] = None
            self._custom(item,body["params"],result,state,sid,scan)
        for original, updated in zip(targets,revised):
            original.clear()
            original.update(updated)
        self._drop_problems(scan)
        self._json(HTTPStatus.OK, next(r for r in targets if r["ruleId"] == body["ruleId"]))

    def _post_rules_approve(self, body, token, sid):
        if set(body) != {"ruleId"} or not isinstance(body["ruleId"], str):
            fail("INVALID_REQUEST", "Expected a ruleId")
        scan_id, state, rule = self._find_rule(sid, body["ruleId"])
        self._cards_ready(token, sid, scan_id)
        if rule.get("needs"):
            fail("LD_RULE_INCOMPLETE", "The rule still needs parameters")
        rule["state"] = "approved"
        library.append_rule(self._library_dir(), rule)
        self._drop_problems(scan_id)
        self._json(HTTPStatus.OK, rule)

    def _post_rules_remove(self, body, token, sid):
        scan_id,state,targets,_ = self._scoped(body,token,sid,editing=False)
        for target in targets:
            state["rules"].remove(target)
        for order, item in enumerate(state["rules"], 1):
            item["order"] = order
        self._drop_problems(scan_id)
        self._json(HTTPStatus.OK, {"removed": True})

    def _post_rules_reorder(self, body, token, sid):
        if set(body) != {"scanId", "ruleIds"} or not isinstance(body["scanId"], str) \
                or not isinstance(body["ruleIds"], list):
            fail("INVALID_REQUEST", "Expected scanId and ruleIds")
        scan_id = body["scanId"]
        saved, inputs, decisions, state = self._rules_state(sid, scan_id)
        decided = self._cards_ready(token, sid, scan_id)
        current = {rule["ruleId"] for rule in state["rules"]}
        if set(body["ruleIds"]) != current or len(body["ruleIds"]) != len(current):
            fail("LD_RULE_INVALID", "ruleIds must be exactly the current rule set")
        rank = {rule_id: index for index, rule_id in enumerate(body["ruleIds"])}
        state["rules"].sort(key=lambda rule: rank[rule["ruleId"]])
        for order, rule in enumerate(state["rules"], 1):
            rule["order"] = order
        self._drop_problems(scan_id)
        self._json(HTTPStatus.OK, {
            "rules": state["rules"],
            "rulesHash": rule_mod.rules_hash(
                state["rules"], decisions, decided,
                approved_key_rules(self.app, sid, scan_id))})

    # -- grouping (AI) ----------------------------------------------------------

    def _post_grouping(self, route, body, token, sid):
        handlers = {
            "/api/large/grouping/disclosure": self._post_grouping_disclosure,
            "/api/large/grouping/propose": self._post_grouping_propose,
            "/api/large/grouping/review": self._post_grouping_review,
            "/api/large/grouping/approve": self._post_grouping_approve,
        }
        handlers[route](body, token, sid)

    def _grouping_runner(self):
        runner = getattr(self.app, "large_grouping_runner", None)
        if runner is None:
            from pbip_assistant.adapters.codex.large_grouping import (
                CodexLargeGroupingRunner)
            runner = CodexLargeGroupingRunner(
                workspace_manager=self.app.runtime.temp_workspaces)
            self.app.large_grouping_runner = runner
        return runner

    def _group_inputs(self, body, token, sid, propose=False):
        fields = {"scanId","table","column"}
        if (not all(isinstance(body.get(k),str) for k in fields)
                or set(body) - fields - {"tables"} - ({"acknowledged"} if propose else set())
                or (propose and body.get("acknowledged") is not True)):
            fail("INVALID_REQUEST","Expected the selected column and acknowledgement")
        scan,table,col = body["scanId"],body["table"],body["column"]
        tables = body.get("tables",[])
        if (not isinstance(tables,list) or not all(isinstance(t,str) for t in tables)
                or len(set(tables))!=len(tables) or table in tables):
            fail("INVALID_REQUEST","Invalid table selection")
        saved,_,decisions,state = self._rules_state(sid,scan)
        self._cards_ready(token,sid,scan)
        result = self.app.large_jobs.result(token,saved[1])
        self._check_table_column(result,table,col)
        choices = []
        columns = {table:col}
        for other,match in self._matching_columns(result,table,col):
            valid = bool(match and match["kind"]=="text")
            choices.append(dict(table=other,applicable=valid,reason=None if valid else "kind"))
            if other in tables and valid:
                columns[other] = match["name"]
        if len(columns) != len(tables)+1:
            fail("INVALID_REQUEST","Incompatible table selection")
        from collections import Counter
        total, counts_by_table = Counter(), {}
        all_counts = self._value_counts(sid,scan)
        for name,column in columns.items():
            counts = self._column_counts(result,all_counts,name,column)
            if counts is None:
                grouping.grouping_too_many()
            counts_by_table[name] = counts
            total.update(counts)
        merged, reps = grouping.local_counts(total)
        package = grouping.build_package(col, merged)
        details = dict(localMerged=len(total)-len(merged),sameName=choices)
        return package, details, columns, counts_by_table, total, merged, reps, decisions

    def _post_grouping_disclosure(self, body, token, sid):
        package,details,*_ = self._group_inputs(body,token,sid)
        self._json(HTTPStatus.OK, dict(package, **details))

    def _post_grouping_propose(self, body, token, sid):
        package,details,columns,counts,total,merged,reps,decisions = self._group_inputs(
            body, token, sid, propose=True)
        scan_id = body["scanId"]
        signature = _signature(decisions)
        response = self._grouping_runner()(package)
        if _signature(self._scan_state(sid,scan_id)[2]) != signature:
            fail("LD_JOB_UNKNOWN", "Scan decisions changed")
        reviewed = {row["value"]:row for row in grouping.check_response(response, merged)}
        rows = []
        for value in sorted(total, key=lambda k: (-total[k], k)):
            rep = reps[value]
            row = reviewed[rep]
            source = ("ai" if value == rep else "local") if row["group"] is not None else None
            rows.append(dict(row, value=value, rows=total[value], source=source))
        lookup_id = _identifier("lk_")
        lookups = getattr(self.app, "_large_lookups", None)
        if lookups is None:
            lookups = {}
            self.app._large_lookups = lookups
        group_column = "Nhom_" + body["column"].split("_")[0].lower()
        lookups[lookup_id] = {
            "sid": sid, "scanId": scan_id, "table": body["table"],
            "column": body["column"], "groupColumn": group_column,
            "signature": signature, "columns": columns, "counts": counts,
            "rows": {row["value"]: dict(row) for row in rows}}
        self._json(HTTPStatus.OK, {"lookupId": lookup_id, "table": body["table"],
                                   "column": body["column"],
                                   "groupColumn": group_column, "rows": rows, **details})

    def _lookup_entry(self, sid, lookup_id):
        entry = getattr(self.app, "_large_lookups", {}).get(lookup_id)
        if not entry or entry["sid"] != sid:
            fail("LD_JOB_UNKNOWN", "Unknown grouping for this session")
        _, _, decisions = self._scan_state(sid, entry["scanId"])
        if _signature(decisions) != entry["signature"]:
            fail("LD_JOB_UNKNOWN", "The grouping predates the current decisions")
        return entry

    def _post_grouping_review(self, body, token, sid):
        if set(body) != {"lookupId", "rows"} or not isinstance(body["lookupId"], str):
            fail("INVALID_REQUEST", "Expected lookupId and rows")
        entry = self._lookup_entry(sid, body["lookupId"])
        grouping.apply_review(entry, body["rows"])
        entry["reviewed"] = True
        self._json(HTTPStatus.OK, {
            "lookupId": body["lookupId"], "table": entry["table"],
            "column": entry["column"], "groupColumn": entry["groupColumn"],
            "rows": [entry["rows"][value] for value in
                     sorted(entry["rows"], key=lambda v: (-entry["rows"][v]["rows"], v))]})

    def _post_grouping_approve(self, body, token, sid):
        if set(body) != {"lookupId", "groupColumn"} \
                or not isinstance(body["lookupId"], str) \
                or not isinstance(body["groupColumn"], str) \
                or not 1 <= len(body["groupColumn"]) <= 255:
            fail("INVALID_REQUEST", "Expected lookupId and groupColumn")
        entry = self._lookup_entry(sid, body["lookupId"])
        self._cards_ready(token, sid, entry["scanId"])
        if any(row["state"] == "proposed" for row in entry["rows"].values()) or not entry.get("reviewed"):
            fail("LD_GROUPING_PENDING", "Every grouping row must be approved")
        scan_id = entry["scanId"]
        saved, inputs, decisions, state = self._rules_state(sid, scan_id)
        result = self.app.large_jobs.result(token, saved[1])
        new = []
        group = _identifier("grp_") if len(entry["columns"])>1 else None
        column = body["groupColumn"]
        if not column.strip() or any(ord(c)<32 for c in column):
            rule_mod.rule_invalid("Invalid group column")
        for table, key in entry["columns"].items():
            if not self._column_free(result,state["rules"],table,column):
                rule_mod.rule_invalid("Group column already in use")
            params = {"keys":[key],"from":None,"columns":[column],
                      "lookup":grouping.lookup_table(entry)}
            rule = rule_mod.new_rule(_identifier("rule_"),len(state["rules"])+len(new)+1,
                                     table,"lookup_column",params,"lookup",None,None)
            rule.update(groupId=group, lookupColumn=entry["column"],
                        lookupCounts=dict(entry["counts"][table]),
                        lookupSources={v:row.get("source") for v,row in entry["rows"].items()})
            self._refresh(rule,result,state,sid,scan_id)
            rule["state"] = "approved"
            new.append(rule)
        for item in new:
            library.append_rule(self._library_dir(),item)
        state["rules"].extend(new)
        self._drop_problems(scan_id)
        getattr(self.app,"_large_lookups",{}).pop(body["lookupId"],None)
        self._json(HTTPStatus.OK, dict(new[0],rules=new) if group else new[0])

    # -- problems (AI scoping) -------------------------------------------------

    def _problem_runner(self):
        runner = getattr(self.app, "assistant_problem_runner", None)
        if runner is None:
            from pbip_assistant.adapters.codex.problem_scope import (
                CodexProblemScopeRunner)
            runner = CodexProblemScopeRunner(
                workspace_manager=self.app.runtime.temp_workspaces)
        return runner

    def _post_problems(self, body, token, sid):
        if set(body) != {"scanId", "problems"} \
                or not isinstance(body["scanId"], str) \
                or not isinstance(body["problems"], list):
            fail("INVALID_REQUEST", "Expected scanId and a problems list")
        prompts = body["problems"]
        if not 1 <= len(prompts) <= 10:
            fail("INVALID_REQUEST", "problems needs 1-10 entries")
        cleaned = [entry.strip() if isinstance(entry, str) else ""
                   for entry in prompts]
        if any(not 1 <= len(entry) <= 500 for entry in cleaned):
            fail("INVALID_REQUEST", "Each problem must be 1-500 characters")
        scan_id = body["scanId"]
        saved, inputs, decisions, state = self._rules_state(sid, scan_id)
        self._cards_ready(token, sid, scan_id)
        if any(rule.get("state") != "approved" for rule in state["rules"]):
            fail("LD_RULES_PENDING", "Every rule must be approved first")
        result = self.app.large_jobs.result(token, saved[1])
        # A deepcopy carries the rule-generated columns; the scan's own
        # dataModel is never touched.
        model = deepcopy(result["dataModel"])
        by_name = {entry["name"]: entry for entry in model["tables"]}
        for rule in state["rules"]:
            if rule.get("kind") != "lookup_column" \
                    or rule.get("state") != "approved":
                continue
            entry = by_name.get(rule.get("table"))
            if entry is None:
                continue
            existing = {column["name"] for column in entry["columns"]}
            for column in (rule.get("params") or {}).get("columns") or []:
                if column not in existing:
                    entry["columns"].append({"name": column, "kind": "text"})
                    existing.add(column)
        runner = self._problem_runner()
        problems = []
        for prompt in cleaned:
            response = runner(scope_payload(prompt, model))
            scope = build_problem_scope(prompt, response, model, {})
            kept = ({(item["table"], item["column"]) for item in scope["uses"]}
                    if scope else set())
            dropped, seen = [], set()
            for item in response.get("uses") or []:
                pair = (item.get("table"), item.get("column"))
                if pair in kept or pair in seen:
                    continue
                seen.add(pair)
                dropped.append({"table": item.get("table"),
                                "column": item.get("column")})
            problems.append({
                "problemId": _identifier("pb_"), "prompt": prompt,
                "metric": scope["metric"] if scope else None,
                "uses": [{"table": item["table"], "column": item["column"]}
                         for item in scope["uses"]] if scope else [],
                "joins": confirmed_joins(scope)["joins"] if scope else [],
                "dropped": dropped})
        used = {(item["table"], item["column"])
                for item in problems for item in item["uses"]}
        used_columns = [
            {"table": entry["name"],
             "columns": [column["name"] for column in entry["columns"]
                         if (entry["name"], column["name"]) in used]}
            for entry in model["tables"]
            if any((entry["name"], column["name"]) in used
                   for column in entry["columns"])]
        store = getattr(self.app, "_large_problems", None)
        if store is None:
            store = {}
            self.app._large_problems = store
        store[scan_id] = {"sid": sid, "problems": problems,
                          "usedColumns": used_columns}
        self._json(HTTPStatus.OK, {"problems": problems,
                                   "usedColumns": used_columns})

    # -- clean pass (step 8) ----------------------------------------------------

    def _post_clean_pick(self, body, token, sid):
        if body != {}:
            fail("INVALID_REQUEST", "pick-destination takes no fields")
        chosen = self.app.folder_picker()
        if chosen.get("cancelled"):
            self._json(HTTPStatus.OK, {"cancelled": True, "name": None})
            return
        remember_clean_destination(self.app, sid, chosen["path"])
        self._json(HTTPStatus.OK, {"cancelled": False,
                                   "name": chosen.get("name")})

    def _clean_signature(self, sid, scan_id, decisions, decided, rules):
        """Fingerprint binding a pass-C result to rules + decisions +
        problems; recomputed at `clean/result` to spot staleness."""
        problems = getattr(self.app, "_large_problems", {}).get(scan_id) or {}
        return {"rulesHash": rule_mod.rules_hash(
                    rules, decisions, decided,
                    approved_key_rules(self.app, sid, scan_id)),
                "problemIds": sorted(item["problemId"]
                                     for item in problems.get("problems") or [])}

    def _post_clean_start(self, body, token, sid):
        if set(body) - {"writeUnhandled"} != {"scanId", "mode"} \
                or not isinstance(body.get("writeUnhandled",False),bool) \
                or not isinstance(body["scanId"], str) \
                or body["mode"] not in ("check", "write"):
            fail("INVALID_REQUEST", "Expected scanId and mode check|write")
        scan_id = body["scanId"]
        saved, inputs, decisions, state = self._rules_state(sid, scan_id)
        decided = self._cards_ready(token, sid, scan_id)
        if any(rule.get("state") != "approved" for rule in state["rules"]):
            fail("LD_RULES_PENDING", "Every rule must be approved first")
        result = self.app.large_jobs.result(token, saved[1])
        _, root, selection_copy, stamps = inputs
        table_names = [file["tableName"] for file in selection_copy["files"]]
        if len({name.casefold() for name in table_names}) != len(table_names):
            fail("INVALID_REQUEST",
                 "Two tables would write to the same file name")
        mode = body["mode"]
        destination = None
        if mode == "write":
            remembered = getattr(self.app, "_large_destinations", {}).get(sid)
            if remembered is None:
                fail("LD_DEST_INVALID", "No destination was picked")
            destination = clean_mod.check_destination(remembered, root)
            source_bytes = sum(file["bytes"]
                               for file in selection_copy["files"])
            if shutil.disk_usage(destination).free < source_bytes * 6 // 5:
                fail("LD_DEST_NO_SPACE",
                     "The destination drive lacks room for the clean files")
        cards_entry = getattr(self.app, "_large_cards", {})[scan_id]
        cards_result = self.app.large_jobs.result(token, cards_entry["jobId"])
        card_choices: dict = {}
        for card in cards_result["cards"]:
            card_choices.setdefault(card["tableId"], []).append({
                "column": card["column"], "toTable": card["toTable"],
                "toColumn": card["toColumn"],
                "choice": decided[card["cardId"]]})
        problems = large_problems_state(self.app, sid, scan_id)
        rules = deepcopy([rule for rule in state["rules"]
                          if rule.get("state") == "approved"])
        signature = self._clean_signature(sid, scan_id, decisions, decided,
                                          state["rules"])
        clean_id = _identifier("cln_")
        used = deepcopy(problems["usedColumns"]) if problems["problems"] else None
        with KEYS_LOCK:
            passed = {**result, "duplicateKeys": effective_duplicate_keys(
                self.app, sid, scan_id, result)}
            key_rules = pass_c_key_rules(self.app, sid, scan_id)

        def worker(context):
            return clean_mod.pass_c(
                deepcopy(selection_copy), Path(root), deepcopy(stamps), passed,
                deepcopy(decisions), card_choices, rules, used,
                destination, mode, clean_id, signature["rulesHash"], context,
                deepcopy(problems["problems"]), key_rules,
                write_unhandled=body.get("writeUnhandled", False))

        job_id = self.app.large_jobs.start(token, worker, kind="dryrun")
        cleans = getattr(self.app, "_large_cleans", None)
        if cleans is None:
            cleans = {}
            self.app._large_cleans = cleans
        cleans[job_id] = {"sid": sid, "jobId": job_id, "scanId": scan_id,
                          "signature": signature}
        self._json(HTTPStatus.OK, {"jobId": job_id})

    def _post_clean_result(self, body, token, sid):
        if set(body) != {"jobId"} or not isinstance(body["jobId"], str):
            fail("INVALID_REQUEST", "Expected a jobId")
        job_id = body["jobId"]
        entry = getattr(self.app, "_large_cleans", {}).get(job_id)
        if entry is None or entry["sid"] != sid:
            fail("LD_JOB_UNKNOWN", "Unknown clean job for this session")
        _, _, decisions, state = self._rules_state(sid, entry["scanId"])
        decided = self._cards_ready(token, sid, entry["scanId"])
        current = self._clean_signature(sid, entry["scanId"], decisions,
                                        decided, state["rules"])
        if current != entry["signature"]:
            fail("LD_CLEAN_STALE", "Rules, problems or decisions changed")
        self._json(HTTPStatus.OK,
                   self.app.large_jobs.result(token, job_id))
