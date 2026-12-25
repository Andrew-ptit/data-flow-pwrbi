"""Quality repair operations owned by the Assistant session lock."""

from bisect import bisect_left
from copy import deepcopy
from math import isfinite

from pbip_assistant.errors import InputError
from .assistant_data_model import _identifier_name
from .assistant_quality_payload import build_quality_payload
from .assistant_quality_repair_attempt import QualityRepairAttempt


def _reject(message, code="AF_SPEC_STALE"):
    raise InputError(code, "repair", message)


def _validate_target(target, raw, rows, *, delete):
    fields = {"workbookName", "sheetIds", "sheetId", "sheetName", "tableId", "tableName",
              "rowIndex", "columnIndex", "headers", "values", "numberFormats", "formulas",
              "formulaCells", "valueTypes", "dateSystem"}
    if not isinstance(target, dict) or set(target) != fields:
        _reject("Không xác minh được vùng ghi trong workbook.", "INVALID_REQUEST")
    native = raw.get("qualityNative")
    if (not isinstance(target["sheetId"], str) or not target["sheetId"]
            or not isinstance(target["sheetIds"], list) or target["sheetId"] not in target["sheetIds"]
            or not native or any(target[key] != native[key] for key in ("sheetId", "rowIndex", "columnIndex"))
            or raw["name"] not in (target["sheetName"], target["tableName"])
            or target["sheetName"] != raw["locator"]["sheet"]
            or not all(type(target[k]) is int and target[k] >= 0 for k in ("rowIndex", "columnIndex"))
            or target["headers"] != raw["header"] or rows != raw["rows"]
            or target["dateSystem"] not in ("1900", "1904")
            or target["tableId"] != native.get("tableId")
            or delete and not target["tableId"]):
        _reject("Nguồn đang xem không khớp vùng Excel hiện tại hoặc vùng chưa hỗ trợ xóa.")
    for key in ("values", "numberFormats", "formulas", "formulaCells", "valueTypes"):
        matrix = target[key]
        if (not isinstance(matrix, list) or len(matrix) != len(raw["rows"])
                or any(not isinstance(row, list) or len(row) != len(raw["header"]) for row in matrix)):
            _reject("Kích thước vùng Excel đã thay đổi.")
    if any(type(cell) not in (str, int, float, bool, type(None))
           or type(cell) is float and not isfinite(cell) for row in target["values"] for cell in row):
        _reject("Vùng nguồn có kiểu ô chưa hỗ trợ.")
    if delete and (any(any(row) for row in target["formulaCells"])
                   or any("Error" in row for row in target["valueTypes"])):
        _reject("Bảng có công thức hoặc ô lỗi. Chưa hỗ trợ xóa an toàn.")


class AssistantQualityRepairSession:
    def _quality_repair_revision(self):
        return self._repair_generation, self._snapshot and self._snapshot["snapshotHash"]

    def _guard_quality_repair_refresh(self):
        if self._repair_attempt and self._repair_attempt.phase in ("writing", "finished"):
            _reject("Cần đọc lại nguồn trước khi tính trên dữ liệu đã xử lý.")

    def quality_repair_start(self, body, runner=None):
        from .assistant_quality_repair import (
            auto_evidence, duplicate_rows, normalize_auto, normalize_datetime, SUPPORTED_DATE_FORMATS)

        expected = {"action", "tableId", "warningId", "profileHash", "before", "businessRows"}
        action = body.get("action")
        required = expected | ({"dateFormat"} if action == "normalize"
                               else {"order"} if action == "normalize-date-assumed"
                               else {"style"} if action == "normalize-number-assumed"
                               else {"keyColumns"} if action == "propose-delete" else set())
        if action not in ("normalize", "propose-delete", "normalize-number",
                          "normalize-variants", "normalize-date-assumed",
                          "normalize-number-assumed") or set(body) != required:
            _reject("Yêu cầu sửa chất lượng dữ liệu không đúng hợp đồng.", "INVALID_REQUEST")
        with self._lock:
            self._guard_quality_repair_refresh()
            if (not self._workbook_only or not self._data_model
                    or not self._data_profile or self._data_profile["profileHash"] != body["profileHash"]):
                _reject("Hãy đọc toàn bộ dữ liệu workbook hiện tại trước khi xử lý.")
            warning = next((item for item in self._data_model["warnings"]
                            if item["id"] == body["warningId"] and item["tableId"] == body["tableId"]), None)
            table = next((item for item in self._data_model["tables"] if item["tableId"] == body["tableId"]), None)
            expected_level = 2 if action == "normalize-variants" else 1
            if not warning or warning["level"] != expected_level or not table or table["measuredOn"]["mode"] != "full":
                _reject("Phát hiện không còn hiệu lực hoặc chưa được kiểm tra toàn bộ.")
            measured_tables, _ = self._measurement_inputs()
            raw = next((item for item in measured_tables if item["name"] == table["name"]), None)
            if raw is None:
                _reject("Không xác minh được bảng nguồn.")
            before = body["before"]
            delete = action == "propose-delete"
            _validate_target(before, raw, body["businessRows"], delete=delete)
            revision = self._quality_repair_revision()
            report = {"worksheetRowOffset": before["rowIndex"]}
            if delete:
                if warning["code"] not in ("DQ_DUPLICATE_KEY", "DQ_DUPLICATE_ROW"):
                    _reject("Phát hiện không áp dụng được thao tác xóa.")
                columns = body["keyColumns"]
                if (not isinstance(columns, list) or not columns
                        or any(not isinstance(column, str) or column not in raw["header"] for column in columns)
                        or len(set(columns)) != len(columns)):
                    _reject("Chọn các cột khóa hợp lệ.", "INVALID_REQUEST")
                report.update(duplicate_rows(before["values"], [raw["header"].index(column) for column in columns],
                                             number_formats=before["numberFormats"]))
                affected = len({row for group in report["duplicateGroups"]
                                for row in [group["keepRow"], *group["removeRows"]]}
                               | {row for group in report["conflictGroups"] for row in group["rows"]})
                report.update(affectedRows=affected, deleteCount=len(report["deleteRows"]),
                              keepCount=len(report["duplicateGroups"]),
                              conflictRows=sum(len(group["rows"]) for group in report["conflictGroups"]),
                              missingKeyCount=len(report["missingKeyRows"]),
                              keyColumns=list(columns), worksheetColumnOffset=before["columnIndex"])
                if not report["deleteRows"]:
                    return {"status": "needs_verification", **report}
                plan = {"action": "delete", "deleteRows": report["deleteRows"]}
                report.update(changed=len(report["deleteRows"]),
                              unresolved=sum(len(group["rows"]) for group in report["conflictGroups"])
                              + len(report["missingKeyRows"]))
                report["status"] = "partial_expected" if report["unresolved"] else "verified"
                deleted = plan["deleteRows"]
                def retained_row(row):
                    return row - bisect_left(deleted, row)
                final_report = {**report,
                    "conflictGroups": [{"rows": [retained_row(row) for row in group["rows"]]}
                                       for group in report["conflictGroups"]],
                    "missingKeyRows": [retained_row(row) for row in report["missingKeyRows"]],
                }
                attempt = QualityRepairAttempt(revision, before, plan, final_report)
                self._repair_attempt = attempt
                return {**report, "status": "review_required", "attemptId": attempt.id,
                        "proposalHash": attempt.proposal_hash}
            if action == "normalize-number":
                return self._start_number_repair(warning, table, raw, before, revision, report)
            if action == "normalize-date-assumed":
                return self._start_assumed_date(warning, table, raw, before, revision, report,
                                                body["order"])
            if action == "normalize-number-assumed":
                return self._start_assumed_number(warning, raw, before, revision, report,
                                                  body["style"])
            if action == "normalize-variants":
                return self._start_variant_repair(warning, raw, before, revision, report)
            column = warning.get("column")
            description = next((item for item in table["columns"] if item["name"] == column), {})
            if (column not in raw["header"] or not (warning["code"] == "DQ_DATE_AS_TEXT"
                    or warning["code"] == "DQ_MIXED_TYPE" and
                    (description.get("kind") in ("date", "datetime") or description.get("suggestedKind") in ("date", "datetime")))):
                _reject("Phát hiện này chưa hỗ trợ chuẩn hóa ngày giờ.")
            if self._value_access != "granted":
                _reject("Cần cấp quyền đọc mẫu cho AI.", "AF_VALUE_ACCESS_REQUIRED")
            fmt = body["dateFormat"]
            if fmt not in SUPPORTED_DATE_FORMATS and fmt != "auto":
                return {"status": "needs_verification", "reasonCode": "format_not_selected",
                        "message": "Hãy chọn định dạng ngày giờ đã xác nhận."}
            index = raw["header"].index(column)
            protected = {row for row, mask in enumerate(before["formulaCells"])
                         if mask[index] or before["valueTypes"][row][index] == "Error"}
            values = [None if pos in protected else row[index]
                      for pos, row in enumerate(before["values"])]
            formats = [row[index] for row in before["numberFormats"]]
            if fmt == "auto":
                result = normalize_auto(values, date_system=before["dateSystem"],
                                        number_formats=formats)
                description = ("auto (mỗi ô đọc theo dấu phân cách của nó; "
                               "thứ tự đã chứng minh tại máy)")
            else:
                result = normalize_datetime(values, date_format=fmt,
                                            date_system=before["dateSystem"],
                                            number_formats=formats)
                description = fmt
            changes = result["changes"]
            unresolved = sorted(set(result["unresolvedRows"]) | protected)
            report.update(changed=len(changes), unresolved=len(unresolved), unresolvedRows=unresolved,
                          unchanged=len(result["unchangedRows"]),
                          blank=len(set(result["blankRows"]) - protected),
                          worksheetColumnOffset=before["columnIndex"] + index)
            if fmt == "auto" and auto_evidence(values) is None:
                return {"status": "needs_verification", "reasonCode": "order_unproven",
                        "dateFormat": fmt, **report}
            if not changes:
                return {"status": "needs_verification", "reasonCode": "format_no_match",
                        "dateFormat": fmt, **report}
            scoped_raw = {"id": table["tableId"], "name": raw["name"], "header": [column],
                          "rows": [[row[index]] for row in raw["rows"]]}
            profile = deepcopy(self._data_profile)
            profile["tables"] = [entry for entry in profile["tables"] if entry["tableId"] == table["tableId"]]
            for entry in profile["tables"]:
                entry["columns"] = [item for item in entry["columns"] if item["name"] == column]
            profile["findings"] = [item for item in profile["findings"] if item["id"] == warning.get("sourceFindingId")]
            payload = build_quality_payload([scoped_raw], profile)
            sent_rows = sum(entry["sentRows"] for entry in payload["tables"])

        decision = runner(payload, description)

        with self._lock:
            self._guard_quality_repair_refresh()
            if self._value_access != "granted" or revision != self._quality_repair_revision():
                _reject("Nguồn hoặc quyền đọc mẫu đã thay đổi trong khi xử lý.")
            if decision not in ("normalize_datetime", "needs_verification"):
                _reject("AI trả quy tắc ngoài danh mục.", "CODEX_RESPONSE_INVALID")
            if decision != "normalize_datetime":
                return {**report, "status": "needs_verification", "reasonCode": "ai_needs_verification",
                        "dateFormat": fmt, "sentRows": sent_rows}
            plan = {"action": "normalize", "columnIndex": index, "changes": changes}
            report.update(status="partial_expected" if unresolved else "verified", sentRows=sent_rows)
            attempt = QualityRepairAttempt(revision, before, plan, report)
            self._repair_attempt = attempt
            return {"status": "ready", "attemptId": attempt.id, "plan": plan, "sentRows": sent_rows}

    def _start_number_repair(self, warning, table, raw, before, revision, report):
        from .assistant_quality_repair import normalize_number, number_style
        from .assistant_cells import cell_kind, number_text_kind

        column = warning.get("column")
        if warning["code"] != "DQ_NUMBER_AS_TEXT" or column not in raw["header"]:
            _reject("Phát hiện này chưa hỗ trợ đổi sang số.")
        index = raw["header"].index(column)
        protected = {row for row, mask in enumerate(before["formulaCells"])
                     if mask[index] or before["valueTypes"][row][index] == "Error"}
        values = [None if pos in protected else row[index]
                  for pos, row in enumerate(before["values"])]
        formats = [row[index] for row in before["numberFormats"]]
        blank_rows = {row for row, value in enumerate(values)
                      if row not in protected and (value is None or value == ""
                      or (isinstance(value, str) and not value.strip()))}
        report.update(worksheetColumnOffset=before["columnIndex"] + index)
        description = next((item for item in table["columns"] if item["name"] == column), {})
        kind = description.get("kind") or description.get("suggestedKind")
        style = number_style(values)
        if style not in ("A", "B"):
            candidates = [row for row, value in enumerate(values)
                          if isinstance(value, str) and value.strip() and number_text_kind(value)
                          and (kind == "text" or cell_kind(value) != "number")]
            report.update(changed=0, unresolved=len(candidates), unresolvedRows=candidates,
                          unchanged=0, blank=len(blank_rows))
            return {"status": "needs_verification", "reasonCode": "style_unproven", **report}
        result = normalize_number(values, style=style, kind=kind, number_formats=formats)
        unresolved = sorted(set(result["unresolvedRows"]) | protected)
        report.update(changed=len(result["changes"]), unresolved=len(unresolved),
                      unresolvedRows=unresolved, unchanged=len(result["unchangedRows"]),
                      blank=len(set(result["blankRows"]) - protected))
        if not result["changes"]:
            return {"status": "needs_verification", "reasonCode": "format_no_match", **report}
        plan = {"action": "normalize-number", "columnIndex": index, "changes": result["changes"]}
        report["status"] = "partial_expected" if unresolved else "verified"
        attempt = QualityRepairAttempt(revision, before, plan, report)
        self._repair_attempt = attempt
        return {"status": "ready", "attemptId": attempt.id, "plan": plan}

    def _start_variant_repair(self, warning, raw, before, revision, report):
        from .assistant_quality_repair import normalize_variants

        column = warning.get("column")
        if warning["code"] != "DQ_CASE_WHITESPACE_VARIANT" or column not in raw["header"]:
            _reject("Phát hiện này chưa hỗ trợ sửa cách viết.")
        index = raw["header"].index(column)
        protected = {row for row, mask in enumerate(before["formulaCells"])
                     if mask[index] or before["valueTypes"][row][index] == "Error"}
        values = [None if pos in protected else row[index]
                  for pos, row in enumerate(before["values"])]
        formats = [row[index] for row in before["numberFormats"]]
        result = normalize_variants(values, number_formats=formats)
        unresolved = sorted(set(result["unresolvedRows"]) | protected)
        report.update(changed=len(result["changes"]), unresolved=len(unresolved),
                      unresolvedRows=unresolved, unchanged=len(result["unchangedRows"]),
                      blank=len(set(result["blankRows"]) - protected),
                      worksheetColumnOffset=before["columnIndex"] + index)
        if not result["changes"]:
            return {"status": "needs_verification", "reasonCode": "format_no_match", **report}
        plan = {"action": "normalize-variants", "columnIndex": index, "changes": result["changes"]}
        report["status"] = "partial_expected" if unresolved else "verified"
        attempt = QualityRepairAttempt(revision, before, plan, report)
        self._repair_attempt = attempt
        return {"status": "ready", "attemptId": attempt.id, "plan": plan}

    def _start_assumed_date(self, warning, table, raw, before, revision, report, order):
        from .assistant_quality_repair import normalize_date_assumed
        from .assistant_cells import date_evidence

        column = warning.get("column")
        description = next((item for item in table["columns"] if item["name"] == column), {})
        if (warning["code"] not in ("DQ_DATE_AS_TEXT", "DQ_MIXED_TYPE")
                or column not in raw["header"]
                or description.get("kind") not in ("date", "datetime")
                and description.get("suggestedKind") not in ("date", "datetime")):
            _reject("Phát hiện này chưa hỗ trợ quy ước ngày/tháng.")
        if order not in ("DMY", "MDY"):
            _reject("Chọn ngày trước hoặc tháng trước.", "INVALID_REQUEST")
        index = raw["header"].index(column)
        protected = {row for row, mask in enumerate(before["formulaCells"])
                     if mask[index] or before["valueTypes"][row][index] == "Error"}
        values = [None if pos in protected else row[index]
                  for pos, row in enumerate(before["values"])]
        formats = [row[index] for row in before["numberFormats"]]
        report.update(worksheetColumnOffset=before["columnIndex"] + index)
        evidence = date_evidence(values)
        if not any(shape["order"] in ("conflict", "unknown") for shape in evidence["shapes"]):
            report.update(changed=0, unresolved=0, unresolvedRows=[], unchanged=0, blank=0)
            return {"status": "needs_verification", "reasonCode": "order_already_proven", **report}
        result = normalize_date_assumed(values, order=order, date_system=before["dateSystem"],
                                        number_formats=formats)
        unresolved = sorted(set(result["unresolvedRows"]) | protected)
        report.update(changed=len(result["changes"]), unresolved=len(unresolved),
                      unresolvedRows=unresolved, unchanged=len(result["unchangedRows"]),
                      blank=len(set(result["blankRows"]) - protected))
        if not result["changes"]:
            return {"status": "needs_verification", "reasonCode": "format_no_match", **report}
        plan = {"action": "normalize-date-assumed", "columnIndex": index,
                "changes": result["changes"]}
        report["status"] = "partial_expected" if unresolved else "verified"
        attempt = QualityRepairAttempt(revision, before, plan, report)
        self._repair_attempt = attempt
        return {"status": "ready", "attemptId": attempt.id, "plan": plan}

    def _start_assumed_number(self, warning, raw, before, revision, report, style):
        from .assistant_quality_repair import normalize_number_assumed, number_style

        column = warning.get("column")
        if warning["code"] != "DQ_NUMBER_AS_TEXT" or column not in raw["header"]:
            _reject("Phát hiện này chưa hỗ trợ quy ước dấu thập phân.")
        if style not in ("A", "B"):
            _reject("Chọn dấu phẩy ngăn nghìn hoặc dấu phẩy thập phân.", "INVALID_REQUEST")
        index = raw["header"].index(column)
        protected = {row for row, mask in enumerate(before["formulaCells"])
                     if mask[index] or before["valueTypes"][row][index] == "Error"}
        values = [None if pos in protected else row[index]
                  for pos, row in enumerate(before["values"])]
        formats = [row[index] for row in before["numberFormats"]]
        report.update(worksheetColumnOffset=before["columnIndex"] + index)
        if number_style(values) in ("A", "B"):
            report.update(changed=0, unresolved=0, unresolvedRows=[], unchanged=0, blank=0)
            return {"status": "needs_verification", "reasonCode": "style_already_proven", **report}
        result = normalize_number_assumed(values, style=style, number_formats=formats)
        unresolved = sorted(set(result["unresolvedRows"]) | protected)
        report.update(changed=len(result["changes"]), unresolved=len(unresolved),
                      unresolvedRows=unresolved, unchanged=len(result["unchangedRows"]),
                      blank=len(set(result["blankRows"]) - protected))
        if not result["changes"]:
            return {"status": "needs_verification", "reasonCode": "format_no_match", **report}
        plan = {"action": "normalize-number-assumed", "columnIndex": index,
                "changes": result["changes"]}
        report["status"] = "partial_expected" if unresolved else "verified"
        attempt = QualityRepairAttempt(revision, before, plan, report)
        self._repair_attempt = attempt
        return {"status": "ready", "attemptId": attempt.id, "plan": plan}

    def quality_repair_precheck(self, body):
        """Read-only scope check before the key form. Never creates an attempt."""
        expected = {"action", "tableId", "warningId", "profileHash", "before", "businessRows", "nativeReason"}
        if body.get("action") != "precheck-delete" or set(body) != expected:
            _reject("Yêu cầu kiểm tra vùng không đúng hợp đồng.", "INVALID_REQUEST")
        with self._lock:
            before = body["before"]
            if not isinstance(before, dict):
                _reject("Yêu cầu kiểm tra vùng không đúng hợp đồng.", "INVALID_REQUEST")
            offset = before.get("rowIndex")
            def result(status, reason, suggested=(), unique=()):
                return {"status": status, "reasonCode": reason, "suggestedKey": list(suggested),
                        "measuredUniqueColumns": list(unique), "worksheetRowOffset": offset}
            try:
                self._guard_quality_repair_refresh()
            except InputError:
                return result("source_changed", "measurement_stale")
            if (not self._workbook_only or not self._data_model or not self._data_profile
                    or self._data_profile["profileHash"] != body["profileHash"]):
                return result("source_changed", "measurement_stale")
            warning = next((item for item in self._data_model["warnings"]
                            if item["id"] == body["warningId"] and item["tableId"] == body["tableId"]), None)
            table = next((item for item in self._data_model["tables"] if item["tableId"] == body["tableId"]), None)
            if (not warning or warning["level"] != 1
                    or warning["code"] not in ("DQ_DUPLICATE_KEY", "DQ_DUPLICATE_ROW")):
                return result("source_changed", "warning_gone")
            if not table or table["measuredOn"]["mode"] != "full":
                return result("sampled", "sampled")
            measured_tables, _ = self._measurement_inputs()
            raw = next((item for item in measured_tables if item["name"] == table["name"]), None)
            if raw is None:
                return result("source_changed", "table_gone")
            native = raw.get("qualityNative") or {}
            if before.get("tableId") is not None and native.get("tableId") is None:
                return result("source_changed", "converted_to_table")
            try:
                _validate_target(before, raw, body["businessRows"], delete=False)
            except InputError:
                return result("source_changed", "values_changed")
            if body["nativeReason"] == "plain_range" or before.get("tableId") is None:
                return result("plain_range", "plain_range")
            formula_or_error = (any(any(row) for row in before["formulaCells"])
                                or any("Error" in row for row in before["valueTypes"]))
            if body["nativeReason"] is not None:
                return result("unsupported", "formula_or_error" if formula_or_error else body["nativeReason"])
            if formula_or_error:
                return result("unsupported", "formula_or_error")
            grain = table.get("grain") or {}
            if warning["code"] == "DQ_DUPLICATE_KEY":
                suggested = [column for column in (warning.get("columns") or []) if column in raw["header"]]
                if not suggested and warning.get("column") in raw["header"]:
                    suggested = [warning["column"]]
            elif grain.get("confidence") == "user" and grain.get("keys"):
                suggested = [column for column in grain["keys"] if column in raw["header"]]
            else:
                suggested = []
            if not suggested:
                identifier = next((column for column in raw["header"] if _identifier_name(column)), None)
                suggested = [identifier] if identifier else [raw["header"][0]]
            measured_unique = [column["name"] for column in table.get("columns") or []
                               if column["name"] not in suggested
                               and ("candidateKey" in (column.get("flags") or [])
                                    or (grain.get("confidence") != "user"
                                        and column["name"] in (grain.get("keys") or [])))]
            return result("eligible", None, suggested, measured_unique)

    def quality_repair_date_formats(self, body):
        """Read-only candidate counts for one date warning. Never creates an attempt."""
        expected = {"action", "tableId", "warningId", "profileHash"}
        if body.get("action") != "date-formats" or set(body) != expected:
            _reject("Yêu cầu dò định dạng không đúng hợp đồng.", "INVALID_REQUEST")
        from .assistant_quality_repair import date_format_candidates

        with self._lock:
            if (not self._workbook_only or not self._data_model or not self._data_profile
                    or self._data_profile["profileHash"] != body["profileHash"]):
                return {"status": "source_changed"}
            warning = next((item for item in self._data_model["warnings"]
                            if item["id"] == body["warningId"] and item["tableId"] == body["tableId"]), None)
            table = next((item for item in self._data_model["tables"] if item["tableId"] == body["tableId"]), None)
            if not warning or warning["level"] != 1 or not table or table["measuredOn"]["mode"] != "full":
                return {"status": "source_changed"}
            column = warning.get("column")
            description = next((item for item in table["columns"] if item["name"] == column), {})
            measured_tables, _ = self._measurement_inputs()
            raw = next((item for item in measured_tables if item["name"] == table["name"]), None)
            if raw is None or column not in raw["header"]:
                return {"status": "source_changed"}
            if not (warning["code"] == "DQ_DATE_AS_TEXT"
                    or warning["code"] == "DQ_MIXED_TYPE" and
                    (description.get("kind") in ("date", "datetime")
                     or description.get("suggestedKind") in ("date", "datetime"))):
                return {"status": "source_changed"}
            index = raw["header"].index(column)
            values = [row[index] for row in raw["rows"]]
            return {"status": "ok",
                    "candidates": date_format_candidates(values, date_system="1900"),
                    "total": len(values)}

    def quality_repair_cancel(self, body):
        with self._lock:
            if set(body) != {"attemptId"} or not isinstance(body.get("attemptId"), str):
                _reject("Yêu cầu hủy không đúng hợp đồng.", "INVALID_REQUEST")
            attempt = self._repair_attempt
            if attempt is None or body["attemptId"] != attempt.id:
                return {"status": "cancelled"}
            if attempt.phase in ("writing", "finished"):
                _reject("Lượt xử lý đã bắt đầu ghi, không hủy được.")
            self._repair_attempt = None
            return {"status": "cancelled"}

    def quality_repair_result(self, action, body):
        with self._lock:
            attempt = self._repair_attempt
            if attempt is None or body.get("attemptId") != attempt.id:
                _reject("Lượt xử lý không còn hiệu lực.")
            if action == "begin":
                if attempt.plan["action"] == "normalize" and self._value_access != "granted":
                    _reject("Quyền đọc mẫu đã thay đổi.", "AF_VALUE_ACCESS_REQUIRED")
                return {**attempt.begin(self._quality_repair_revision(), body.get("observed"), body.get("proposalHash")),
                        "plan": deepcopy(attempt.plan)}
            return attempt.complete(body.get("observed"), recover=action == "recover")
