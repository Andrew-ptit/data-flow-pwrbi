"""Codex adapter for step-10 DAX measure proposals (feature 014, T215).

Mirrors `adapters.codex.large_grouping`: a closed-schema preflight runs
before any data is submitted, the payload key set is checked against the
step-10 contract (structure only — `prompt`, `metric`, `tables`,
`relationships`, `calendar`, `uses`, plus `previous` on a repair call),
and the answer is re-validated in code without trusting Codex output.
Written but never exercised in the scripted stage-C checks; the CLI only
instantiates it when no ``--responder-file`` is given.
"""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
from typing import Any

from pbip_assistant.adapters.codex.execution import (
    assert_closed_schema, classify_codex_failure, run_structured_process,
)
from pbip_assistant.codex_excel import MAX_RESPONSE_CHARS, find_codex_executable
from pbip_assistant.coordinator_runtime import TempWorkspaceManager, operation_workspace
from pbip_assistant.core.resources import schema_path
from pbip_assistant.errors import InputError


LARGE_MEASURE_SCHEMA_PATH = schema_path(
    "codex_large_measure_response.schema.json")
PROMPT_INSTRUCTION = (
    "Bạn đề xuất một chỉ số DAX cho bài toán nghiệp vụ. "
    "Chỉ trả về JSON theo schema; expression là một biểu thức DAX đơn, "
    "không dùng EVALUATE/DEFINE/EXTERNALMEASURE và không có chú thích; "
    "name dài 1-100 ký tự, không chứa [ hay ]; groupBy là "
    "{\"table\": ..., \"column\": ...} hoặc null.\n\n"
)
_PAYLOAD_KEYS = {"prompt", "metric", "tables", "relationships",
                 "calendar", "uses", "previous"}
_NAME_LIMIT = 100
_EXPR_LIMIT = 4000


def _load_and_preflight_measure_schema(
        path: Path = LARGE_MEASURE_SCHEMA_PATH) -> dict[str, Any]:
    """Fail closed before Codex sees data if the bundled schema drifts."""
    try:
        schema = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise InputError(
            "CODEX_SCHEMA_INVALID", "codexSchema",
            "Measure schema is unavailable or invalid",
        ) from exc
    if not isinstance(schema, dict):
        raise InputError("CODEX_SCHEMA_INVALID", "codexSchema",
                         "Measure schema must be an object")
    assert_closed_schema(schema)
    properties = schema.get("properties")
    if not isinstance(properties, dict) \
            or set(properties) != {"name", "table", "expression",
                                   "groupBy"}:
        raise InputError("CODEX_SCHEMA_INVALID", "codexSchema",
                         "Measure schema fields differ from the contract")
    if set(schema.get("required") or []) != {"name", "table",
                                            "expression", "groupBy"}:
        raise InputError("CODEX_SCHEMA_INVALID", "codexSchema",
                         "Measure required fields differ from the contract")
    name = properties["name"]
    if name.get("type") != "string" or name.get("maxLength") != _NAME_LIMIT:
        raise InputError("CODEX_SCHEMA_INVALID", "codexSchema",
                         "Measure name limit differs from the contract")
    expression = properties["expression"]
    if expression.get("type") != "string" \
            or expression.get("maxLength") != _EXPR_LIMIT:
        raise InputError("CODEX_SCHEMA_INVALID", "codexSchema",
                         "Measure expression limit differs from the contract")
    return schema


def _validate_response(response: Any) -> dict[str, Any]:
    """Enforce the closed response schema without trusting Codex output."""
    if not isinstance(response, dict) \
            or set(response) != {"name", "table", "expression", "groupBy"}:
        raise InputError("CODEX_RESPONSE_INVALID", "codex",
                         "Codex measure must match the closed schema")
    if not isinstance(response["name"], str) \
            or not 1 <= len(response["name"]) <= _NAME_LIMIT:
        raise InputError("CODEX_RESPONSE_INVALID", "codex.name",
                         "Codex measure name is invalid")
    if not isinstance(response["table"], str) or not response["table"]:
        raise InputError("CODEX_RESPONSE_INVALID", "codex.table",
                         "Codex measure table is invalid")
    if not isinstance(response["expression"], str) \
            or not 1 <= len(response["expression"]) <= _EXPR_LIMIT:
        raise InputError("CODEX_RESPONSE_INVALID", "codex.expression",
                         "Codex measure expression is invalid")
    group_by = response["groupBy"]
    if group_by is not None and (
            not isinstance(group_by, dict)
            or set(group_by) != {"table", "column"}
            or not isinstance(group_by["table"], str)
            or not isinstance(group_by["column"], str)):
        raise InputError("CODEX_RESPONSE_INVALID", "codex.groupBy",
                         "Codex measure groupBy is invalid")
    return response


def _check_payload(payload: Any) -> None:
    """Refuse to send anything but the step-10 contract keys."""
    if not isinstance(payload, dict) or set(payload) - _PAYLOAD_KEYS \
            or not {"prompt", "tables", "uses"} <= set(payload):
        raise InputError("MEASURE_PAYLOAD_INVALID", "payload",
                         "Measure payload carries keys outside the contract")


class CodexLargeMeasureRunner:
    """Return the validated measure proposal of one isolated Codex call."""

    def __init__(self, *, timeout_seconds: int = 180,
                 workspace_manager: TempWorkspaceManager | None = None
                 ) -> None:
        self.timeout_seconds = timeout_seconds
        self.workspace_manager = workspace_manager

    def __call__(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self.propose(payload)

    def propose(self, payload: dict[str, Any]) -> dict[str, Any]:
        _check_payload(payload)
        schema = _load_and_preflight_measure_schema()  # preflight before data
        executable = find_codex_executable()
        if not executable:
            raise InputError("CODEX_UNAVAILABLE", "codex",
                             "Codex CLI is not available")
        instruction = PROMPT_INSTRUCTION + json.dumps(
            payload, ensure_ascii=False, separators=(",", ":"))
        with operation_workspace(
                self.workspace_manager,
                legacy_prefix="assistant-large-measure-codex-") as folder:
            schema_file = folder / "large_measure.schema.json"
            schema_file.write_text(json.dumps(schema, ensure_ascii=False),
                                   encoding="utf-8")
            try:
                result = run_structured_process(
                    executable, schema_file, instruction, cwd=folder,
                    timeout_seconds=self.timeout_seconds,
                    process_runner=subprocess.run,
                )
            except subprocess.TimeoutExpired:
                raise InputError("CODEX_TIMEOUT", "codex",
                                 "Codex measure timed out") from None
            except OSError:
                raise InputError("CODEX_UNAVAILABLE", "codex",
                                 "Could not start Codex CLI") from None
        if result.returncode:
            code, detail = classify_codex_failure(
                result.stderr,
                schema_detail="Codex rejected the measure schema",
                failed_detail="Codex could not propose a measure",
            )
            raise InputError(code, "codex", detail)
        if len(result.stdout) > MAX_RESPONSE_CHARS:
            raise InputError("CODEX_RESPONSE_LIMIT", "codex",
                             "Codex measure response exceeded the limit")
        try:
            response = json.loads(result.stdout)
        except json.JSONDecodeError:
            raise InputError("CODEX_RESPONSE_INVALID", "codex",
                             "Codex did not return JSON") from None
        return _validate_response(response)
