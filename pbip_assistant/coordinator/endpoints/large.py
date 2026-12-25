"""Step 1 of the local large-source workflow."""
from copy import deepcopy
import hashlib
from http import HTTPStatus
import json
from pathlib import Path, PureWindowsPath
import secrets
from urllib.parse import urlsplit

import unicodedata

from pbip_assistant.errors import InputError
from pbip_assistant.sources.preparation.inventory import safe_sheet_name
from pbip_assistant.sources.stream.reader import (
    MAX_BYTES_PER_SET, MAX_BYTES_PER_FILE, detect_reading, StreamError,
)
from pbip_assistant.sources.stream.sample import column_index, register_sample_content
from pbip_assistant.sources.stream.scan import scan, write_sample


def fail(code, detail):
    raise InputError(code, "large", detail)


def identifier(prefix):
    return prefix + secrets.token_hex(16)


def source_path(root, relative):
    if not isinstance(relative, str) or not relative or len(relative) > 2048:
        fail("INVALID_REQUEST", "Expected a relative file name")
    parts = relative.replace("\\", "/").split("/")
    if (PureWindowsPath(relative).anchor or any(p in {"", ".", ".."} or
            p.endswith((" ", ".")) or PureWindowsPath(p).is_reserved() or
            any(ord(c) < 32 or c in '<>:"|?*' for c in p) for p in parts)):
        fail("LD_SOURCE_OUTSIDE", "Source must be inside the selected folder")
    path = root.joinpath(*parts)
    if path.suffix.lower() not in {".csv", ".xlsx"}:
        fail("LD_SOURCE_UNSUPPORTED", "Expected CSV or XLSX")
    for entry in (path, *path.parents):
        stat = entry.lstat()
        if entry.is_symlink() or getattr(stat, "st_file_attributes", 0) & 0x400:
            fail("LD_SOURCE_OUTSIDE", "Reparse points are not supported")
    if not path.is_file():
        fail("LD_SOURCE_UNREADABLE", "Expected a regular file")
    return path


def stamp(path):
    stat = path.stat()
    return stat.st_size, stat.st_mtime_ns, stat.st_dev, stat.st_ino


def selection(root, body):
    items = body.get("items")
    if set(body) != {"items"} or not isinstance(items, list) or not items:
        fail("INVALID_REQUEST", "Select at least one file")
    files, questions, seen, names, stamps = [], [], set(), set(), {}
    total = 0

    def question(kind, file, candidates):
        questions.append(dict(questionId=identifier("q_"), kind=kind,
                              fileId=file["fileId"], candidates=candidates))

    for item in items:
        if not isinstance(item, dict) or not set(item) <= {"relativePath", "sheets"} \
                or "relativePath" not in item:
            fail("INVALID_REQUEST", "Expected a relative file name")
        path = source_path(root, item["relativePath"])
        if path in seen:
            fail("INVALID_REQUEST", "Repeated source")
        seen.add(path)
        mark = stamp(path)
        size = mark[0]
        total += size
        if size > MAX_BYTES_PER_FILE or total > MAX_BYTES_PER_SET:
            fail("LD_SOURCE_LIMIT", "File exceeds 512 MiB" if size > MAX_BYTES_PER_FILE else "Selection exceeds 1 GiB")
        relative = path.relative_to(root).as_posix()
        material = json.dumps([relative, mark]).encode()
        file = dict(fileId="f_" + hashlib.sha256(material).hexdigest(), name=path.name,
                    kind=path.suffix[1:].lower(), bytes=size, tableName=path.stem)
        reading = detect_reading(path)
        if stamp(path) != mark:
            fail("LD_SOURCE_UNREADABLE", "Source changed during selection")
        if file["kind"] == "csv":
            if "sheets" in item:
                fail("INVALID_REQUEST", "Only workbooks take a sheets list")
            candidates = reading.pop("candidates")
            if not candidates:
                fail("LD_SOURCE_UNREADABLE", "No supported delimiter detected")
            if reading["delimiter"] is None:
                question("delimiter", file, candidates)
            file["reading"] = reading
            stamps[file["fileId"]] = {"stamp": mark, "relative": relative}
            if file["tableName"].casefold() in names:
                question("tableName", file, [])
            names.add(file["tableName"].casefold())
            files.append(file)
            continue
        populated = reading["sheets"]
        if not populated:
            fail("LD_SOURCE_UNREADABLE", "Workbook contains no populated worksheet")
        wanted = item.get("sheets")
        if wanted is not None and (
                not isinstance(wanted, list) or not wanted
                or len(set(wanted)) != len(wanted)
                or any(not isinstance(sheet, str) or sheet not in populated
                       for sheet in wanted)):
            fail("INVALID_REQUEST", "Choose existing populated worksheets")
        chosen = [sheet for sheet in populated
                  if wanted is None or sheet in wanted]
        if len(chosen) == 1:
            # A file producing one entry keeps the single-file identity and
            # the file-stem table name.
            file["sheets"] = populated
            file["sheet"] = chosen[0]
            file["reading"] = {"sheet": chosen[0]}
            stamps[file["fileId"]] = {"stamp": mark, "relative": relative}
            if file["tableName"].casefold() in names:
                question("tableName", file, [])
            names.add(file["tableName"].casefold())
            files.append(file)
            continue
        for sheet in chosen:
            material = json.dumps([relative, mark, sheet]).encode()
            entry = dict(fileId="f_" + hashlib.sha256(material).hexdigest(),
                         name=path.name, kind=file["kind"], bytes=size,
                         sheets=populated, sheet=sheet,
                         reading={"sheet": sheet},
                         tableName=sheet.strip())
            stamps[entry["fileId"]] = {"stamp": mark, "relative": relative}
            table = entry["tableName"]
            if (not table or len(table) > 255
                    or any(ord(c) < 32 or c in "/\\:" for c in table)
                    or table.casefold() in names):
                question("tableName", entry, [])
            names.add(table.casefold())
            files.append(entry)
    return dict(selectionId=identifier("sel_"), files=files, questions=questions,
                ready=not questions), stamps


def apply_answers(current, body):
    answers = body.get("answers")
    if set(body) != {"selectionId", "answers"} or not isinstance(answers, list) or not answers:
        fail("INVALID_REQUEST", "Expected reading answers")
    result = deepcopy(current)
    pending = {q["questionId"]: q for q in result["questions"]}
    files = {f["fileId"]: f for f in result["files"]}
    for answer in answers:
        if not isinstance(answer, dict) or set(answer) != {"questionId", "value"}:
            fail("INVALID_REQUEST", "Invalid answer shape")
        key, value = answer["questionId"], answer["value"]
        q = pending.pop(key, None) if isinstance(key, str) else None
        if not q or not isinstance(value, str):
            fail("INVALID_REQUEST", "Unknown question or invalid answer")
        file, kind = files[q["fileId"]], q["kind"]
        if kind == "tableName":
            if (not value.strip() or value != value.strip() or len(value) > 255 or
                    any(ord(c) < 32 or c in "/\\:" for c in value) or
                    any(f is not file and f["tableName"].casefold() == value.casefold() for f in files.values())):
                fail("INVALID_REQUEST", "Choose a unique table name")
            file["tableName"] = value
        elif value in q["candidates"]:
            file["reading"][kind] = value
        else:
            fail("INVALID_REQUEST", "Choose a listed reading option")
    result.update(questions=list(pending.values()), ready=not pending)
    return result


def large_scan_state(app, session_id, scan_id):
    """(scan_entry, scan_inputs, duplicate_decisions) for a session's scan."""
    saved = getattr(app, "_large_scans", {}).get(scan_id)
    inputs = getattr(app, "_large_scan_inputs", {}).get(saved[1]) if saved else None
    if not saved or saved[0] != session_id or not inputs or inputs[0] != session_id:
        fail("LD_JOB_UNKNOWN", "Unknown scan for this session")
    decisions = getattr(app, "_large_duplicate_decisions", {}).get(scan_id, {})
    return saved, inputs, decisions


def large_value_counts(app, session_id, scan_id):
    """Retained per-column value counts of a session's scan, or None."""
    saved = getattr(app, "_large_scans", {}).get(scan_id)
    if not saved or saved[0] != session_id:
        fail("LD_JOB_UNKNOWN", "Unknown scan for this session")
    return getattr(app, "_large_value_counts", {}).get(scan_id)


def close_session_state(app, session_id):
    """Drop a session's large-flow state, closing any still-prepared workspace."""
    from pbip_assistant.coordinator.endpoints.large_clean import close_clean_state
    close_clean_state(app, session_id)
    saved = getattr(app, "_large_selection", None)
    if saved and saved[0] == session_id:
        app._large_selection = None
    scans = getattr(app, "_large_scans", None)
    if scans:
        scan_ids = [scan_id for scan_id, entry in scans.items() if entry[0] == session_id]
        for scan_id in scan_ids:
            scans.pop(scan_id, None)
        decisions = getattr(app, "_large_duplicate_decisions", None)
        if decisions:
            for scan_id in scan_ids:
                decisions.pop(scan_id, None)
        kept = getattr(app, "_large_value_counts", None)
        if kept:
            for scan_id in scan_ids:
                kept.pop(scan_id, None)
    inputs = getattr(app, "_large_scan_inputs", None)
    if inputs:
        for job_id in [job_id for job_id, entry in inputs.items()
                       if entry[0] == session_id]:
            inputs.pop(job_id, None)
    samples = getattr(app, "_large_samples", None)
    if samples:
        for sample_id, record in list(samples.items()):
            if record.get("sid") == session_id:
                if record.get("state") == "prepared":
                    record["workspace"].__exit__(None, None, None)
                samples.pop(sample_id, None)


FOLDER_IMPORT_ENABLED = False


class LargeEndpoints:
    def _large_error(self, code, detail, *, path="large", status=HTTPStatus.BAD_REQUEST):
        self._error(status, code, detail, path=path)

    SCAN_ROUTES = {"/api/large/scan/start", "/api/large/scan/status",
                   "/api/large/scan/cancel", "/api/large/scan/result"}
    SAMPLE_ROUTES = {"/api/large/sample/prepare", "/api/large/sample/confirm",
                     "/api/large/sample/import", "/api/large/sample/resample"}
    DECISION_ROUTE = "/api/large/duplicate-decision"
    DECISIONS = {"drop_identical", "keep_all"}

    def _post_large_pending(self):
        body = self._read_json(512 * 1024)
        route = urlsplit(self.path).path
        if route not in ({"/api/large/select", "/api/large/reading", self.DECISION_ROUTE}
                         | self.SCAN_ROUTES | self.SAMPLE_ROUTES):
            self._large_error("NOT_IMPLEMENTED", "This large-data step is not implemented",
                              status=HTTPStatus.NOT_IMPLEMENTED)
            return
        store = self.app.preparation
        token = self.headers.get("X-Local-Token", "")
        sid = self.app.runtime.sessions.authenticate(token, touch=False).session_id
        try:
            if not isinstance(body, dict):
                fail("INVALID_REQUEST", "Expected a JSON object")
            if route in self.SCAN_ROUTES:
                self._post_scan(route, body, token, sid)
                return
            if route == self.DECISION_ROUTE:
                self._post_decision(body, token, sid)
                return
            if route in self.SAMPLE_ROUTES:
                self._post_sample(route, body, token, sid)
                return
            with store._lock:
                root = store._picked_folders.get(sid)
                if root is None:
                    fail("LD_SOURCE_OUTSIDE", "Select a source folder first")
                if route.endswith("/reading"):
                    saved = getattr(self.app, "_large_selection", None)
                    if not saved or saved[:2] != (sid, root) or body.get("selectionId") != saved[2]["selectionId"]:
                        fail("INVALID_REQUEST", "Unknown selection for this folder and session")
                    result = apply_answers(saved[2], body)
                    self.app._large_selection = (sid, root, result, saved[3])
            if route.endswith("/select"):
                result, stamps = selection(Path(root), body)
                with store._lock:
                    if store._picked_folders.get(sid) != root:
                        fail("LD_SOURCE_OUTSIDE", "Selected folder changed")
                    self.app._large_selection = (sid, root, result, stamps)
            self._json(HTTPStatus.OK, result)
        except StreamError as exc:
            code = exc.code if exc.code in {"LD_SOURCE_LIMIT", "LD_SOURCE_OUTSIDE"} else "LD_SOURCE_UNREADABLE"
            self._large_error(code, exc.detail if code == "LD_SOURCE_LIMIT" else "Cannot read selected source")
        except InputError as exc:
            self._large_error(exc.code, exc.detail)
        except (ValueError, OSError, OverflowError):
            self._large_error("LD_SOURCE_UNREADABLE", "Cannot read selected source")

    def _post_scan(self, route, body, token, sid):
        if route == "/api/large/scan/start":
            if set(body) != {"selectionId"} or not isinstance(body["selectionId"], str):
                fail("INVALID_REQUEST", "Expected a selectionId")
            saved = getattr(self.app, "_large_selection", None)
            store = self.app.preparation
            with store._lock:
                picked = store._picked_folders.get(sid)
            if (not saved or saved[0] != sid or saved[1] != picked
                    or saved[2]["selectionId"] != body["selectionId"]
                    or not saved[2].get("ready")):
                fail("INVALID_REQUEST", "Unknown or incomplete selection")
            selection_copy = deepcopy(saved[2])
            stamps = deepcopy(saved[3])
            root = Path(saved[1])

            def worker(context):
                return scan(selection_copy, root, stamps, context)

            job_id = self.app.large_jobs.start(token, worker, kind="scan")
            inputs = getattr(self.app, "_large_scan_inputs", None)
            if inputs is None:
                inputs = {}
                self.app._large_scan_inputs = inputs
            inputs[job_id] = (sid, str(root), selection_copy, stamps)
            self._json(HTTPStatus.OK, {"jobId": job_id})
            return
        if set(body) != {"jobId"} or not isinstance(body["jobId"], str):
            fail("INVALID_REQUEST", "Expected a jobId")
        job_id = body["jobId"]
        if route == "/api/large/scan/status":
            result = self.app.large_jobs.status(token, job_id)
        elif route == "/api/large/scan/cancel":
            result = self.app.large_jobs.cancel(token, job_id)
        else:
            result = self.app.large_jobs.result(token, job_id)
            value_counts = result.pop("_valueCounts", None)
            scans = getattr(self.app, "_large_scans", None)
            if scans is None:
                scans = {}
                self.app._large_scans = scans
            scans[result["scanId"]] = (sid, job_id)
            if value_counts is not None:
                kept = getattr(self.app, "_large_value_counts", None)
                if kept is None:
                    kept = {}
                    self.app._large_value_counts = kept
                kept[result["scanId"]] = value_counts
            samples = getattr(self.app, "_large_samples", None) or {}
            lowered = max((record["lowered"] for record in samples.values()
                           if record["jobId"] == job_id), default=0)
            if lowered and isinstance(result.get("samplePlan"), dict):
                result["samplePlan"]["lowered"] = lowered
        self._json(HTTPStatus.OK, result)

    def _post_decision(self, body, token, sid):
        if set(body) not in ({"scanId", "tableId", "choice"},
                              {"scanId", "tableId", "choice", "origin", "columns"}):
            fail("INVALID_REQUEST", "Expected scanId, tableId and choice")
        scan_id, table_id, choice = body["scanId"], body["tableId"], body["choice"]
        if (not isinstance(scan_id, str) or not isinstance(table_id, str)
                or choice not in self.DECISIONS):
            fail("INVALID_REQUEST", "Choose drop_identical or keep_all")
        saved = getattr(self.app, "_large_scans", {}).get(scan_id)
        if not saved or saved[0] != sid:
            fail("LD_JOB_UNKNOWN", "Unknown scan for this session")
        result = self.app.large_jobs.result(token, saved[1])
        table = next((entry for entry in result["dataModel"]["tables"]
                      if entry.get("tableId") == table_id), None)
        if table is None:
            fail("INVALID_REQUEST", "Unknown table in this scan")
        from pbip_assistant.coordinator.endpoints.large_keys import (
            KEYS_LOCK, effective_duplicate_keys)
        with KEYS_LOCK:  # atomic against key-rule commits (017)
            from pbip_assistant.sources.stream.keys import decision_id
            entries = [entry for entry in effective_duplicate_keys(self.app, sid, scan_id, result)
                       if entry["tableId"] == table_id and ("columns" not in body or (
                           body["columns"] == entry["columns"] and
                           body["origin"] == entry.get("origin", "scan")))]
            if len(entries) != 1:
                fail("INVALID_REQUEST", "Choose one pending duplicate key and its origin")
            duplicate = entries[0]
            rows = table["rowCount"]
            rows_after = rows - duplicate.get("identicalRows", 0) \
                if choice == "drop_identical" else rows
            decisions = getattr(self.app, "_large_duplicate_decisions", None)
            if decisions is None:
                decisions = {}
                self.app._large_duplicate_decisions = decisions
            decisions.setdefault(scan_id, {})[decision_id(duplicate)] = {
                "scanId": scan_id, "tableId": table_id, "choice": choice,
                "rowsAfter": rows_after}
        self._json(HTTPStatus.OK, {"rowsAfter": rows_after})

    def _sample_import(self, body, sid, record):
        """Run the existing preparation import chain inside the sample workspace."""
        store = self.app.preparation
        existing_names = list(body["existingNames"])
        try:
            inventory = store.inventory(
                sid, body["preparationId"],
                str(self.app.runtime.temp_workspaces.root), record["importItems"],
                expected_claim_version=body["expectedClaimVersion"])
            sheet_ids = {}
            for entry in inventory["inventory"]["sheets"]:
                sheet_ids.setdefault(entry["fileId"], []).append(entry["sourceSheetId"])
            file_ids = {entry["fileName"]: entry["fileId"]
                        for entry in inventory["inventory"]["files"]}
            used = {unicodedata.normalize("NFC", name).casefold() for name in existing_names}
            wanted = [dict(sheet) for sheet in record["sheets"]]
            if record["examples"]["rows"]:
                wanted.append({"table": "examples",
                               "sheetName": record["examples"]["sheetName"],
                               "rows": record["examples"]["rows"]})
            mappings = []
            for index, item in enumerate(record["importItems"]):
                source_ids = sheet_ids.get(file_ids.get(item["fileName"])) or []
                if index >= len(wanted) or not source_ids:
                    fail("INVALID_REQUEST", "Sample workspace no longer matches its prepared files")
                wanted[index]["finalName"] = safe_sheet_name(wanted[index]["sheetName"], used)
                mappings.append({"fileId": file_ids[item["fileName"]],
                                 "sourceSheetId": source_ids[0],
                                 "proposedName": wanted[index]["finalName"]})
            review = store.review_import(sid, body["preparationId"],
                                         inventory["inventory"]["inventoryHash"],
                                         mappings, existing_names)
            transfer = store.packages(sid, body["preparationId"], review["reviewHash"],
                                      body.get("dateSystem"), reuse_reviewed=False)
        except InputError as exc:
            self._large_error(exc.code, exc.detail, status=(
                HTTPStatus.CONFLICT if exc.code.startswith("DP_") else HTTPStatus.BAD_REQUEST))
            return
        record["written"] = {entry["finalName"]: entry["rows"] for entry in wanted}
        examples = dict(record["examples"])
        if examples["rows"]:
            examples["sheetName"] = wanted[-1]["finalName"]
        self._json(HTTPStatus.OK, {
            "sampleId": body["sampleId"], "transfer": transfer,
            "sheets": [{"table": entry["table"], "sheetName": entry["finalName"],
                        "mode": entry.get("mode"), "rows": entry["rows"],
                        "marker": entry.get("marker"), "label": entry.get("label")}
                       for entry in wanted[:len(record["sheets"])]],
            "examples": examples})

    def _post_sample(self, route, body, token, sid):
        if route.endswith("/import"):
            required = {"sampleId", "preparationId", "expectedClaimVersion", "existingNames"}
            if (set(body) != required and set(body) != required | {"dateSystem"}
                    or not isinstance(body["sampleId"], str)
                    or not isinstance(body["preparationId"], str)
                    or type(body["expectedClaimVersion"]) is not int or body["expectedClaimVersion"] < 0
                    or not isinstance(body["existingNames"], list) or len(body["existingNames"]) > 200
                    or any(not isinstance(name, str) for name in body["existingNames"])
                    or body.get("dateSystem") not in (None, "1900", "1904")):
                fail("INVALID_REQUEST", "Expected sampleId, preparationId, expectedClaimVersion and existingNames")
            record = getattr(self.app, "_large_samples", {}).get(body["sampleId"])
            if not record or record["sid"] != sid or record["state"] != "prepared":
                fail("LD_JOB_UNKNOWN", "Unknown sample for this session")
            self._sample_import(body, sid, record)
            return
        if route.endswith("/resample"):
            if (set(body) != {"scanId", "key"} or not isinstance(body["scanId"], str)
                    or not isinstance(body["key"], str)
                    or not body["key"].strip() or len(body["key"]) > 255):
                fail("INVALID_REQUEST", "Expected scanId and a column name")
            saved = getattr(self.app, "_large_scans", {}).get(body["scanId"])
            inputs = getattr(self.app, "_large_scan_inputs", {}).get(saved[1]) if saved else None
            if not saved or saved[0] != sid or not inputs or inputs[0] != sid:
                fail("LD_JOB_UNKNOWN", "Unknown scan for this session")
            result = self.app.large_jobs.result(token, saved[1])
            profiles = {table["name"]: [column["name"] for column in table.get("columns", [])]
                        for table in result["dataProfile"]["tables"]}
            if any(entry["mode"] == "sample"
                   and column_index(profiles.get(entry["table"], []), body["key"]) is None
                   for entry in result["samplePlan"]["tables"]):
                fail("INVALID_REQUEST", "Key must be a column of every sampled table")
            _, root, selection_copy, stamps = inputs
            scan_id, key = body["scanId"], body["key"]

            def worker(context):
                return scan(selection_copy, Path(root), stamps, context,
                            scan_id=scan_id, sample_key=key)

            job_id = self.app.large_jobs.start(token, worker, kind="scan")
            self.app._large_scan_inputs[job_id] = inputs
            self._json(HTTPStatus.OK, {"jobId": job_id})
            return
        if route.endswith("/confirm"):
            if set(body) != {"sampleId", "sheets"} or not isinstance(body["sampleId"], str):
                fail("INVALID_REQUEST", "Expected sampleId and sheets")
            record = getattr(self.app, "_large_samples", {}).get(body["sampleId"])
            if not record or record["sid"] != sid:
                fail("LD_JOB_UNKNOWN", "Unknown sample for this session")
            sheets = body["sheets"]
            if not isinstance(sheets, list):
                fail("INVALID_REQUEST", "Expected written sheets")
            # A response can be lost after cleanup. Only acknowledge the same
            # receipt, never reopen the workspace or grant a second import.
            if record["state"] == "written":
                if sheets != record["receipt"] or any(type(s["rowsWritten"]) is not int for s in sheets):
                    fail("INVALID_REQUEST", "Sample was confirmed with a different receipt")
                self._json(HTTPStatus.OK, {"state": "written"})
                return
            seen = []
            for item in sheets:
                if (not isinstance(item, dict)
                        or set(item) != {"table", "sheetName", "rowsWritten"}
                        or not isinstance(item["sheetName"], str) or not isinstance(item["table"], str)
                        or type(item["rowsWritten"]) is not int or item["rowsWritten"] < 0
                        or record["written"].get(item["sheetName"]) != item["rowsWritten"]):
                    fail("INVALID_REQUEST", "Written sheets do not match the prepared sample")
                seen.append(item["sheetName"])
            if sorted(seen) != sorted(record["written"]):
                fail("INVALID_REQUEST", "Written sheets do not match the prepared sample")
            record["workspace"].__exit__(None, None, None)
            record["receipt"] = sheets
            record["state"] = "written"
            self._json(HTTPStatus.OK, {"state": "written"})
            return
        if set(body) != {"scanId"} or not isinstance(body["scanId"], str):
            fail("INVALID_REQUEST", "Expected a scanId")
        saved = getattr(self.app, "_large_scans", {}).get(body["scanId"])
        inputs = getattr(self.app, "_large_scan_inputs", {}).get(saved[1]) if saved else None
        if not saved or saved[0] != sid or not inputs or inputs[0] != sid:
            fail("LD_JOB_UNKNOWN", "Unknown scan for this session")
        result = self.app.large_jobs.result(token, saved[1])
        _, root, selection_copy, stamps = inputs
        workspace_cm = self.app.runtime.temp_workspaces.workspace()
        workspace = workspace_cm.__enter__()
        sample_id = identifier("smp_")
        try:
            written = write_sample(Path(root), selection_copy, stamps,
                                   result["samplePlan"], result["dataProfile"]["findings"],
                                   Path(workspace.path), sample_id)
        except BaseException:
            workspace_cm.__exit__(None, None, None)
            raise
        record = {"sid": sid, "scanId": body["scanId"], "jobId": saved[1],
                  "workspace": workspace_cm, "state": "prepared",
                  "lowered": written["lowered"],
                  "sheets": written["sheets"], "examples": written["examples"],
                  "importItems": written["importItems"],
                  "written": {sheet["sheetName"]: sheet["rows"] for sheet in written["sheets"]}}
        if written["examples"]["rows"]:
            record["written"][written["examples"]["sheetName"]] = written["examples"]["rows"]
        samples = getattr(self.app, "_large_samples", None)
        if samples is None:
            samples = {}
            self.app._large_samples = samples
        samples[sample_id] = record
        for sheet in written["sheets"]:
            if sheet["mode"] == "sample":
                register_sample_content(sheet["contentHash"])
        if written.get("examplesHash"):
            register_sample_content(written["examplesHash"])
        self._json(HTTPStatus.OK, {"sampleId": sample_id, "sheets": written["sheets"],
                                   "examples": written["examples"],
                                   "importItems": written["importItems"]})
