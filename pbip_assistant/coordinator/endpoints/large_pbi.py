"""Steps 9-10 of the large-source workflow over HTTP (feature 014).

Six routes drive the same cores the live CLI uses:

- ``pbi/instances`` lists the Power BI Desktop windows (body ``{}``).
- ``pbi/build/start`` + ``pbi/build/result`` run the step-9 build as a
  ``"pbi"`` background job over the session's most recent write pass C.
- ``pbi/measures/propose`` + ``pbi/measures/result`` run step-10
  proposals the same way, gated on a recorded ``allMatch`` build.
- ``pbi/measures/create`` synchronously creates the listed tested
  proposals (a handful of MCP calls, no responder).

Error handling follows the step-1..8 conventions: ``fail``/`InputError`
map to the usual 400 ``{"error": {code, detail, path}}``; errors inside a
background job surface as ``result.error`` with a 200, per contract.  No
response carries the clean-folder path, cell values or raw MCP messages.
Session bookkeeping lives on ``app._large_pbi`` keyed by scanId and is
dropped by :func:`close_pbi_state` from ``_session_invalidated``.
"""
from __future__ import annotations

import json
import os
from http import HTTPStatus
from pathlib import Path
from urllib.parse import urlsplit

from pbip_assistant.errors import InputError
from pbip_assistant.powerbi.live.mcp_client import LiveError
from pbip_assistant.powerbi.live import build as build_mod
from pbip_assistant.powerbi.live import measures as measures_mod
from pbip_assistant.coordinator.endpoints.large_clean import (
    clean_write_state, fail)

_PBI_TIMEOUT = 300.0  # long: a human may cancel a hanging refresh
_PBI_SYNC_TIMEOUT = 30.0  # a synchronous request may not hold the pane
_CANCEL_NOTE = ("Các đối tượng đã tạo còn trong mô hình; "
                "chạy lại lệnh sẽ hoàn tất phần còn lại.")


def close_pbi_state(app, session_id) -> None:
    """Drop a session's step-9/10 records; called on session invalidate."""
    store = getattr(app, "_large_pbi", None)
    if store:
        for scan_id in [key for key, entry in store.items()
                        if entry.get("sid") == session_id]:
            store.pop(scan_id, None)


class LargePbiEndpoints:
    """The six ``/api/large/pbi/*`` commands."""

    PBI_ROUTES = {"/api/large/pbi/instances",
                  "/api/large/pbi/build/start",
                  "/api/large/pbi/build/result",
                  "/api/large/pbi/measures/propose",
                  "/api/large/pbi/measures/result",
                  "/api/large/pbi/measures/create"}

    def _post_large_pbi_pending(self):
        body = self._read_json(512 * 1024)
        route = urlsplit(self.path).path
        if route not in self.PBI_ROUTES:
            self._large_error(
                "NOT_IMPLEMENTED",
                "This large-data step is not implemented",
                status=HTTPStatus.NOT_IMPLEMENTED)
            return
        token = self.headers.get("X-Local-Token", "")
        sid = self.app.runtime.sessions.authenticate(
            token, touch=False).session_id
        try:
            if not isinstance(body, dict):
                fail("INVALID_REQUEST", "Expected a JSON object")
            if route == "/api/large/pbi/instances":
                self._post_pbi_instances(body)
            elif route == "/api/large/pbi/build/start":
                self._post_pbi_build_start(body, token, sid)
            elif route == "/api/large/pbi/build/result":
                self._post_pbi_build_result(body, token, sid)
            elif route == "/api/large/pbi/measures/propose":
                self._post_pbi_propose(body, token, sid)
            elif route == "/api/large/pbi/measures/result":
                self._post_pbi_propose_result(body, token, sid)
            elif route == "/api/large/pbi/measures/create":
                self._post_pbi_create(body, token, sid)
        except InputError as exc:
            self._large_error(exc.code, exc.detail)
        except LiveError as exc:
            self._large_error(exc.code,
                              exc.detail or "Power BI MCP error")

    # -- plumbing ------------------------------------------------------------

    def _mcp_argv(self) -> list:
        argv = getattr(self.app, "large_pbi_mcp_command", None)
        if argv:
            return list(argv)
        raw = os.environ.get("LDC_PBI_MCP_COMMAND")
        if raw:
            try:
                parsed = json.loads(raw)
            except ValueError:
                parsed = None
            if isinstance(parsed, list) and parsed \
                    and all(isinstance(x, str) for x in parsed):
                return parsed
        fail("LD_PBI_MCP_MISSING", "no Power BI MCP command configured")

    def _mapping(self) -> str:
        return getattr(self.app, "large_pbi_mapping", None) or "microsoft"

    def _measure_runner(self):
        runner = getattr(self.app, "large_measure_runner", None)
        if runner is None:
            from pbip_assistant.adapters.codex.large_measures import (
                CodexLargeMeasureRunner)
            runner = CodexLargeMeasureRunner(
                workspace_manager=self.app.runtime.temp_workspaces)
            self.app.large_measure_runner = runner
        return runner

    def _pbi_entry(self, sid: str, scan_id: str,
                   create: bool = False) -> dict | None:
        store = getattr(self.app, "_large_pbi", None)
        if store is None:
            if not create:
                return None
            store = {}
            self.app._large_pbi = store
        entry = store.get(scan_id)
        if entry is None and create:
            entry = {"sid": sid}
            store[scan_id] = entry
        if entry is None or entry.get("sid") != sid:
            return None
        return entry

    # -- gates -----------------------------------------------------------------

    def _write_gate(self, token: str, sid: str, scan_id: str) -> dict:
        """The step-9 gate: a current write-mode pass C plus marker."""
        write = clean_write_state(self.app, token, sid, scan_id)
        if write is None or not write["destination"]:
            fail("LD_PBI_CLEAN_REQUIRED",
                 "Finish a write-mode pass C for this scan first")
        if write["stale"]:
            fail("LD_CLEAN_STALE",
                 "Rules, problems or decisions changed since the write")
        try:
            marker = json.loads(
                (Path(write["destination"]) / ".local-data-copilot-clean")
                .read_text(encoding="utf-8"))
        except (OSError, ValueError):
            marker = None
        if not isinstance(marker, dict) \
                or marker.get("cleanId") != write["cleanId"]:
            fail("LD_PBI_CLEAN_REQUIRED",
                 "The clean folder is not the recorded write")
        return write

    def _built_gate(self, token: str, sid: str, scan_id: str):
        """The step-10 gate: a recorded allMatch build of the cleanId."""
        write = clean_write_state(self.app, token, sid, scan_id)
        if write is None or not write["destination"]:
            fail("LD_PBI_CLEAN_REQUIRED",
                 "Finish a write-mode pass C for this scan first")
        entry = self._pbi_entry(sid, scan_id)
        build = dict((entry or {}).get("build") or {})
        if write["stale"] or not build.get("allMatch") \
                or build.get("cleanId") != write["cleanId"]:
            fail("LD_PBI_BUILD_REQUIRED",
                 "Build the model for this clean set first")
        return build, write

    # -- instances ---------------------------------------------------------------

    def _post_pbi_instances(self, body: dict) -> None:
        if body != {}:
            fail("INVALID_REQUEST", "Expected an empty JSON object")
        argv = self._mcp_argv()
        adapter = build_mod.Adapter(argv, mapping=self._mapping(),
                                    timeout=_PBI_SYNC_TIMEOUT)
        try:
            instances = adapter.list_instances()
        finally:
            adapter.close()
        self._json(HTTPStatus.OK, {"instances": [
            {"instanceId": i.get("instanceId"), "title": i.get("title")}
            for i in instances]})

    # -- build --------------------------------------------------------------------

    def _post_pbi_build_start(self, body: dict, token: str,
                              sid: str) -> None:
        if set(body) != {"scanId", "instanceId"} \
                or not isinstance(body["scanId"], str) \
                or not isinstance(body["instanceId"], str):
            fail("INVALID_REQUEST", "Expected scanId and instanceId")
        scan_id = body["scanId"]
        write = self._write_gate(token, sid, scan_id)
        clean_dir = write["destination"]
        mcp_argv = self._mcp_argv()
        mapping = self._mapping()
        instance_id = body["instanceId"]

        def worker(context):
            outcome = build_mod.build_model(
                clean_dir, mcp_argv, mapping=mapping,
                instance_id=instance_id, timeout=_PBI_TIMEOUT,
                job=context)
            return outcome["result"]

        job_id = self.app.large_jobs.start(token, worker, kind="pbi")
        entry = self._pbi_entry(sid, scan_id, create=True)
        entry["build"] = {"jobId": job_id, "cleanId": write["cleanId"],
                          "instanceId": instance_id, "allMatch": None}
        entry.pop("proposals", None)
        self._json(HTTPStatus.OK, {"jobId": job_id})

    def _post_pbi_build_result(self, body: dict, token: str,
                               sid: str) -> None:
        result = self._job_result(body, token, sid)
        if result is _PENDING:
            return
        build = self._record_build(sid, body["jobId"], result)
        if build is not None and "instanceId" not in result:
            # The core result has no instanceId (its key set is pinned);
            # the HTTP response adds it from the session record.
            result = dict(result)
            result["instanceId"] = build.get("instanceId")
        self._json(HTTPStatus.OK, result)

    def _record_build(self, sid: str, job_id: str,
                      result: dict) -> dict | None:
        store = getattr(self.app, "_large_pbi", None) or {}
        for entry in store.values():
            if entry.get("sid") != sid:
                continue
            build = entry.get("build") or {}
            if build.get("jobId") == job_id:
                build["allMatch"] = bool(
                    (result.get("reconcile") or {}).get("allMatch"))
                build["cleanId"] = result.get("cleanId")
                return build
        return None

    # -- measures ------------------------------------------------------------

    def _post_pbi_propose(self, body: dict, token: str, sid: str) -> None:
        if set(body) != {"scanId"} or not isinstance(body["scanId"], str):
            fail("INVALID_REQUEST", "Expected scanId")
        scan_id = body["scanId"]
        build, write = self._built_gate(token, sid, scan_id)
        mcp_argv = self._mcp_argv()
        mapping = self._mapping()
        clean_dir = write["destination"]
        instance_id = build.get("instanceId")

        def worker(context):
            outcome = measures_mod.propose_measures(
                clean_dir, mcp_argv, self._measure_runner(),
                mapping=mapping, instance_id=instance_id,
                approve=None, timeout=_PBI_TIMEOUT, job=context)
            return outcome["result"]

        job_id = self.app.large_jobs.start(token, worker, kind="pbi")
        entry = self._pbi_entry(sid, scan_id, create=True)
        entry["proposals"] = {"jobId": job_id, "measures": None}
        self._json(HTTPStatus.OK, {"jobId": job_id})

    def _post_pbi_propose_result(self, body: dict, token: str,
                                 sid: str) -> None:
        result = self._job_result(body, token, sid)
        if result is _PENDING:
            return
        store = getattr(self.app, "_large_pbi", None) or {}
        for entry in store.values():
            if entry.get("sid") != sid:
                continue
            proposals = entry.get("proposals") or {}
            if proposals.get("jobId") == body["jobId"]:
                if proposals.get("measures") is None:
                    proposals["measures"] = result.get("measures")
                else:
                    # measures/create updates the session items in place;
                    # a re-read returns the current per-item states.
                    result = dict(result)
                    result["measures"] = proposals["measures"]
        self._json(HTTPStatus.OK, result)

    def _post_pbi_create(self, body: dict, token: str, sid: str) -> None:
        if set(body) != {"scanId", "measureIds"} \
                or not isinstance(body["scanId"], str) \
                or not isinstance(body["measureIds"], list) \
                or not all(isinstance(m, str)
                           for m in body["measureIds"]):
            fail("INVALID_REQUEST", "Expected scanId and measureIds")
        scan_id = body["scanId"]
        build, write = self._built_gate(token, sid, scan_id)
        entry = self._pbi_entry(sid, scan_id) or {}
        proposals = entry.get("proposals") or {}
        measures = proposals.get("measures")
        if measures is None:
            job_id = proposals.get("jobId")
            try:
                res = self.app.large_jobs.result(token, job_id) \
                    if job_id else None
            except InputError:
                res = None
            measures = (res or {}).get("measures") if res else None
            if measures is not None:
                proposals["measures"] = measures
        by_id = {m.get("measureId"): m for m in measures or []}
        items = []
        for mid in dict.fromkeys(body["measureIds"]):
            found = by_id.get(mid)
            if found is None or found.get("state") != "tested":
                fail("LD_PBI_MEASURE_NOT_READY",
                     "measureId is not a tested proposal of this session")
            items.append(found)
        if not items:
            self._json(HTTPStatus.OK, {"measures": []})
            return
        outcome = measures_mod.create_measures(
            write["destination"], self._mcp_argv(), items,
            mapping=self._mapping(),
            instance_id=build.get("instanceId"),
            timeout=_PBI_SYNC_TIMEOUT)
        result = outcome["result"]
        # Partial success stays a 200 with the per-item list; only a core
        # rejection that created nothing becomes the usual 400.
        if result.get("error") and not any(
                m.get("state") == "created"
                for m in result.get("measures") or []):
            fail(result["error"]["code"],
                 result["error"].get("detail") or "measure create failed")
        made = {m.get("measureId"): m for m in result["measures"]}
        for item in items:
            got = made.get(item.get("measureId"))
            if got:
                for key in ("state", "reason"):
                    if key in got:
                        item[key] = got[key]
        self._json(HTTPStatus.OK, result)

    # -- shared job plumbing --------------------------------------------------

    def _job_result(self, body: dict, token: str, sid: str):
        """The core result of a done pbi job, or _PENDING once answered."""
        if set(body) != {"jobId"} or not isinstance(body["jobId"], str):
            fail("INVALID_REQUEST", "Expected a jobId")
        try:
            return self.app.large_jobs.result(token, body["jobId"])
        except InputError as exc:
            if exc.code != "LD_JOB_NOT_DONE":
                raise
            status = self.app.large_jobs.status(token, body["jobId"])
            payload = {"jobId": body["jobId"], "state": status["state"]}
            if status["state"] == "cancelled":
                payload["cancelled"] = True
                payload["note"] = _CANCEL_NOTE
            elif status["state"] == "failed":
                payload["error"] = status.get("error")
            self._json(HTTPStatus.OK, payload)
            return _PENDING


_PENDING = object()
