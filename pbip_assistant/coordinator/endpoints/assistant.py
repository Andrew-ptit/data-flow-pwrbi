"""Assistant HTTP composition and engine error mapping, without state authority."""

from http import HTTPStatus
from functools import partial

from pbip_assistant.errors import InputError
from pbip_assistant.adapters.codex.quality_advice import CodexQualityAdviceRunner
from pbip_assistant.adapters.codex.quality_repair import decide_quality_repair
from . import MAX_ASSISTANT_JSON_BYTES
from .assistant_source import AssistantSourceEndpoints
from .assistant_scope import AssistantScopeEndpoints
from .assistant_plan import AssistantPlanEndpoints
from .assistant_exec import AssistantExecEndpoints
from .assistant_freeze import AssistantFreezeEndpoints
from .assistant_record import AssistantRecordEndpoints


class AssistantEndpoints(AssistantSourceEndpoints, AssistantScopeEndpoints,
                         AssistantPlanEndpoints, AssistantExecEndpoints,
                         AssistantFreezeEndpoints, AssistantRecordEndpoints):
    _ASSISTANT_STATUS = {
        **{code: HTTPStatus.CONFLICT for code in (
            "AF_SPEC_STALE", "AF_MISSING_DATA", "AF_FANOUT_RISK", "AF_POLICY_UNSUPPORTED",
            "AF_RECONCILE_FAILED", "AF_SOURCE_LOST", "AF_STAGE_INVALID", "AF_APPROVAL_MISSING",
            "AF_UNDERSTAND_INVALID", "AF_UNDERSTAND_LIMIT", "AF_SAMPLE_ONLY", "PQPC_HISTORY_CONFLICT",
            "AF_VALUE_ACCESS_REQUIRED", "AF_GRAIN_NOT_UNIQUE", "AF_RELATIONSHIP_REJECTED",
            "AF_SCOPE_REQUIRED", "AF_DECISION_REQUIRED",
            "AF_ASSUMPTION_REVIEW_REQUIRED", "AF_DECISION_MISMATCH", "AF_SAMPLE_SOURCE")},
        "AF_WRITE_PARTIAL": HTTPStatus.INTERNAL_SERVER_ERROR,
        "AF_INGEST_FAILED": HTTPStatus.UNPROCESSABLE_ENTITY,
        "ASSISTANT_ROOT_INVALID": HTTPStatus.BAD_REQUEST,
        "ASSISTANT_WORKBOOK_REQUIRED": HTTPStatus.BAD_REQUEST,
        "INVALID_REQUEST": HTTPStatus.BAD_REQUEST,
        "REQUEST_LIMIT": HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
        "CODEX_AUTH_REQUIRED": HTTPStatus.SERVICE_UNAVAILABLE,
        "CODEX_UNAVAILABLE": HTTPStatus.SERVICE_UNAVAILABLE,
        "CODEX_RATE_LIMITED": HTTPStatus.TOO_MANY_REQUESTS,
        "CODEX_TIMEOUT": HTTPStatus.GATEWAY_TIMEOUT,
        "CODEX_FAILED": HTTPStatus.BAD_GATEWAY,
        "CODEX_SCHEMA_INVALID": HTTPStatus.INTERNAL_SERVER_ERROR,
    }

    def _assistant_error(self, exc: BaseException, *, consumed=None) -> None:
        code = exc.code if isinstance(exc, InputError) else "AF_ADAPTER_INVALID"
        detail = exc.detail if isinstance(exc, InputError) else "Nội dung yêu cầu không đúng hợp đồng."
        path = exc.path if isinstance(exc, InputError) else ""
        # Only an error captured under the store's apply lock proves whether
        # this attempt consumed authority. Missing evidence stays unknown.
        extra = {"approvalConsumed": consumed} if type(consumed) is bool else None
        if code == "AF_WRITE_PARTIAL":
            extra = {**(extra or {}), "written": False if consumed is False else None,
                     "retryable": consumed is False}
        self._error(self._ASSISTANT_STATUS.get(code, HTTPStatus.UNPROCESSABLE_ENTITY),
                    code, detail, path=path, extra=extra)

    def _post_assistant_value_access(self):
        try:
            body = self._read_json(MAX_ASSISTANT_JSON_BYTES)
            if set(body) != {"granted"}:
                raise InputError("INVALID_REQUEST", "granted", "Chỉ nhận trường granted (true hoặc false).")
            self._json(HTTPStatus.OK, self.app.assistant.value_access(body["granted"]))
        except (InputError, ValueError) as exc:
            self._assistant_error(exc)

    def _post_assistant_quality_advice(self):
        try:
            body = self._read_json(MAX_ASSISTANT_JSON_BYTES)
            if body:
                raise InputError("INVALID_REQUEST", "request", "Yêu cầu giải thích không nhận trường nào.")
            # The adapter is injected where the Assistant plan runner is; when
            # absent, the real Codex adapter is used. Permission and stage checks
            # stay in the store so nothing leaves it before the grant.
            runner = getattr(self.app, "assistant_quality_runner", None)
            if runner is None:
                runner = CodexQualityAdviceRunner(workspace_manager=self.app.runtime.temp_workspaces)
            self._json(HTTPStatus.OK, self.app.assistant.quality_advice(runner))
        except InputError as exc:
            if exc.code.startswith("CODEX_"):
                raise  # central HTTP handler owns Codex cooldown and slot policy
            self._assistant_error(exc)
        except ValueError as exc:
            self._assistant_error(exc)

    def _quality_repair(self, action):
        try:
            body = self._read_json(MAX_ASSISTANT_JSON_BYTES)
            if action in ("start", "propose-delete"):
                expected_action = body.get("action")
                if action == "propose-delete" and expected_action != "propose-delete":
                    raise InputError("INVALID_REQUEST", "repair", "Thao tác không thuộc lượt xử lý này.")
                if action == "start" and expected_action not in (
                        "normalize", "normalize-number", "normalize-variants",
                        "normalize-date-assumed", "normalize-number-assumed"):
                    raise InputError("INVALID_REQUEST", "repair", "Thao tác không thuộc lượt xử lý này.")
                runner = None
                if expected_action == "normalize":
                    runner = getattr(self.app, "assistant_repair_runner", None) or partial(
                        decide_quality_repair, workspace_manager=self.app.runtime.temp_workspaces)
                result = self.app.assistant.quality_repair_start(body, runner)
            else:
                expected = {"attemptId", "observed"}
                if action == "begin":
                    expected.add("proposalHash")
                if set(body) != expected:
                    raise InputError("INVALID_REQUEST", "repair", "Yêu cầu xử lý không đúng hợp đồng.")
                result = self.app.assistant.quality_repair_result(action, body)
            self._json(HTTPStatus.OK, result)
        except InputError as exc:
            if exc.code.startswith("CODEX_"):
                raise
            self._assistant_error(exc)
        except ValueError as exc:
            self._assistant_error(exc)

    def _post_assistant_quality_repair_start(self):
        self._quality_repair("start")

    def _post_assistant_quality_repair_precheck(self):
        try:
            body = self._read_json(MAX_ASSISTANT_JSON_BYTES)
            self._json(HTTPStatus.OK, self.app.assistant.quality_repair_precheck(body))
        except InputError as exc:
            self._assistant_error(exc)
        except ValueError as exc:
            self._assistant_error(exc)

    def _post_assistant_quality_repair_cancel(self):
        try:
            body = self._read_json(MAX_ASSISTANT_JSON_BYTES)
            self._json(HTTPStatus.OK, self.app.assistant.quality_repair_cancel(body))
        except InputError as exc:
            self._assistant_error(exc)
        except ValueError as exc:
            self._assistant_error(exc)

    def _post_assistant_quality_repair_date_formats(self):
        try:
            body = self._read_json(MAX_ASSISTANT_JSON_BYTES)
            self._json(HTTPStatus.OK, self.app.assistant.quality_repair_date_formats(body))
        except InputError as exc:
            self._assistant_error(exc)
        except ValueError as exc:
            self._assistant_error(exc)

    def _post_assistant_quality_repair_propose_delete(self):
        self._quality_repair("propose-delete")

    def _post_assistant_quality_repair_begin(self):
        self._quality_repair("begin")

    def _post_assistant_quality_repair_complete(self):
        self._quality_repair("complete")

    def _post_assistant_quality_repair_status(self):
        self._quality_repair("recover")
