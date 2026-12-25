"""Thin Assistant scope HTTP adapters; state belongs to the locked store."""

from http import HTTPStatus

from pbip_assistant.errors import InputError
from pbip_assistant.adapters.codex.problem_scope import CodexProblemScopeRunner
from . import MAX_ASSISTANT_JSON_BYTES


class AssistantScopeEndpoints:
    def _post_assistant_grain(self):
        try:
            body = self._read_json(MAX_ASSISTANT_JSON_BYTES)
            if set(body) != {"tableId", "columns"}:
                raise InputError("INVALID_REQUEST", "request", "Chỉ nhận tableId và columns.")
            self._json(HTTPStatus.OK, self.app.assistant.grain(body["tableId"], body["columns"]))
        except InputError as exc:
            if exc.code == "AF_GRAIN_NOT_UNIQUE":
                self._error(HTTPStatus.CONFLICT, exc.code, exc.detail, path=exc.path,
                            extra={"duplicates": getattr(exc, "duplicates", 0),
                                   "blanks": getattr(exc, "blanks", 0)})
            else:
                self._assistant_error(exc)
        except ValueError as exc:
            self._assistant_error(exc)

    def _post_assistant_problem_scope(self):
        try:
            body = self._read_json(MAX_ASSISTANT_JSON_BYTES)
            if set(body) != {"prompt"}:
                raise InputError("INVALID_REQUEST", "request", "Chỉ nhận trường prompt.")
            runner = getattr(self.app, "assistant_problem_runner", None)
            if runner is None:
                runner = CodexProblemScopeRunner(workspace_manager=self.app.runtime.temp_workspaces)
            self._json(HTTPStatus.OK, self.app.assistant.problem_scope(body["prompt"], runner))
        except InputError as exc:
            if exc.code.startswith("CODEX_"):
                raise  # central HTTP handler owns Codex cooldown and slot policy
            self._assistant_error(exc)
        except ValueError as exc:
            self._assistant_error(exc)

    def _post_assistant_assumption_review(self):
        try:
            body = self._read_json(MAX_ASSISTANT_JSON_BYTES)
            if set(body) != {"planningHash", "index", "verdict"}:
                raise InputError("INVALID_REQUEST", "request",
                                 "Chỉ nhận planningHash, index và verdict.")
            self._json(HTTPStatus.OK, self.app.assistant.assumption_review(
                body["planningHash"], body["index"], body["verdict"]))
        except (InputError, ValueError) as exc:
            self._assistant_error(exc)

    def _post_assistant_decision(self):
        try:
            body = self._read_json(MAX_ASSISTANT_JSON_BYTES)
            if set(body) != {"key", "choice", "note"}:
                raise InputError("INVALID_REQUEST", "request", "Chỉ nhận key, choice và note.")
            self._json(HTTPStatus.OK, self.app.assistant.decision(
                body["key"], body["choice"], body["note"]))
        except (InputError, ValueError) as exc:
            self._assistant_error(exc)

    def _post_assistant_problem_scope_manual(self):
        try:
            body = self._read_json(MAX_ASSISTANT_JSON_BYTES)
            if set(body) != {"prompt", "uses"}:
                raise InputError("INVALID_REQUEST", "request", "Chỉ nhận prompt và uses.")
            self._json(HTTPStatus.OK, self.app.assistant.problem_scope_manual(
                body["prompt"], body["uses"]))
        except (InputError, ValueError) as exc:
            self._assistant_error(exc)

    def _post_assistant_relationship_measure(self):
        try:
            body = self._read_json(MAX_ASSISTANT_JSON_BYTES)
            if set(body) != {"fromTable", "fromColumn", "toTable", "toColumn"}:
                raise InputError("INVALID_REQUEST", "request",
                                 "Chỉ nhận fromTable, fromColumn, toTable và toColumn.")
            self._json(HTTPStatus.OK, self.app.assistant.relationship_measure(
                body["fromTable"], body["fromColumn"], body["toTable"], body["toColumn"]))
        except (InputError, ValueError) as exc:
            self._assistant_error(exc)

    def _post_assistant_relationship_answer(self):
        try:
            body = self._read_json(MAX_ASSISTANT_JSON_BYTES)
            if set(body) != {"key", "answer"}:
                raise InputError("INVALID_REQUEST", "request", "Chỉ nhận key và answer.")
            self._json(HTTPStatus.OK, self.app.assistant.relationship_answer(body["key"], body["answer"]))
        except InputError as exc:
            if exc.code == "AF_RELATIONSHIP_REJECTED":
                self._error(HTTPStatus.CONFLICT, exc.code, exc.detail, path=exc.path,
                            extra={"reason": getattr(exc, "reason", None)})
            else:
                self._assistant_error(exc)
        except ValueError as exc:
            self._assistant_error(exc)
