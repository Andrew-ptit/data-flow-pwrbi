"""Analysis HTTP adapters; shared request authorization stays in server.py."""

from __future__ import annotations

from http import HTTPStatus
from pbip_assistant.errors import InputError
from pbip_assistant.coordinator.endpoints import (
    MAX_PLAN_JSON_BYTES, MAX_PROBLEM_CHAIN_JSON_BYTES, MAX_APPLY_JSON_BYTES,
)
from pbip_assistant.codex_excel import analyze_workbook
from pbip_assistant.codex_pq import propose_m
from pbip_assistant.powerquery.advanced import runtime as advanced_runtime


class AnalysisEndpoints:
    def _post_excel_analyze(self) -> None:
        request = self._read_json(MAX_PLAN_JSON_BYTES)
        result = analyze_workbook(
            request.get("prompt"), request.get("workbook"), self.app.codex_runner,
            request.get("formulaListSeparator", ";"),
        )
        self.app.codex_cooldown.note_success()
        self._json(HTTPStatus.OK, result)
        return

    def _post_pq_propose(self) -> None:
        if not advanced_runtime.ADVANCED_M_ENABLED:
            # The only caller is the Advanced M mode; no prompt reaches Codex while it is off.
            self._error(HTTPStatus.GONE, "PQ_ADVANCED_DISABLED",
                        "Chế độ M nâng cao đã tắt. Dùng Typed Steps.")
            return
        request = self._read_json(MAX_PLAN_JSON_BYTES)
        result = propose_m(
            request.get("prompt"), request.get("workbook"), request.get("source"),
            self.app.pq_codex_runner,
        )
        self.app.codex_cooldown.note_success()
        self._json(HTTPStatus.OK, result)
        return

