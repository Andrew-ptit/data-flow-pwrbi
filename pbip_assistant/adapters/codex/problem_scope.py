"""Codex adapter for problem scoping (feature 007, T722).

This module owns the closed-schema preflight, prompt construction, failure
classification and response validation that reach the Codex subprocess for the
first AI call. The structure-only allowlist payload is built by
`pbip_assistant.sources.assistant_problem_scope.scope_payload`, and filtering
the answer against the measured structure stays in that module. Nothing here
mutates session state.

Patch seams are here. `find_codex_executable`, `subprocess.run` and
`_load_and_preflight_scope_schema` are resolved from this module's globals at
call time, so a test that replaces them must target
`pbip_assistant.adapters.codex.problem_scope`.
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
from pbip_assistant.sources.assistant_problem_scope import (
    MAX_CARD_HINTS, MAX_SCOPE_METRIC_CHARS, MAX_SCOPE_USES, _CARD_HINT_TYPES)


PROBLEM_SCOPE_SCHEMA_PATH = schema_path("codex_problem_scope_response.schema.json")
PROMPT_INSTRUCTION = (
    "Bạn xác định bảng và cột mà đề bài cần dùng cho báo cáo. "
    "Chỉ trả về JSON theo schema; chỉ dùng tên bảng và tên cột có trong gói; "
    "không bịa số liệu; không đề nghị thay đổi dữ liệu. "
    "Gói chỉ chứa cấu trúc, không có giá trị ô. "
    "Được nêu cardHints cho cột có thể cần người dùng quyết cách tính; "
    "chỉ dùng năm loại đã cho; không nêu phương án.\n\n"
)
_USE_KEYS = ("table", "column")


def _load_and_preflight_scope_schema(path: Path = PROBLEM_SCOPE_SCHEMA_PATH) -> dict[str, Any]:
    """Fail closed before Codex sees data if the bundled output schema drifts."""
    try:
        schema = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise InputError(
            "CODEX_SCHEMA_INVALID", "codexSchema",
            "Problem-scope schema is unavailable or invalid",
        ) from exc
    if not isinstance(schema, dict):
        raise InputError("CODEX_SCHEMA_INVALID", "codexSchema", "Scope schema must be an object")

    assert_closed_schema(schema)
    properties = schema.get("properties")
    if not isinstance(properties, dict) or set(properties) != {"metric", "uses", "cardHints"}:
        raise InputError("CODEX_SCHEMA_INVALID", "codexSchema", "Scope schema fields differ from the contract")
    metric = properties["metric"]
    if metric.get("type") != "string" or metric.get("maxLength") != MAX_SCOPE_METRIC_CHARS:
        raise InputError("CODEX_SCHEMA_INVALID", "codexSchema", "Scope metric limit differs from the contract")
    uses = properties["uses"]
    if uses.get("type") != "array" or uses.get("maxItems") != MAX_SCOPE_USES:
        raise InputError("CODEX_SCHEMA_INVALID", "codexSchema", "Scope uses limit differs from the contract")
    item = uses.get("items")
    if isinstance(item, dict) and isinstance(item.get("$ref"), str):
        reference = item["$ref"]
        if not reference.startswith("#/$defs/"):
            raise InputError("CODEX_SCHEMA_INVALID", "codexSchema", "Scope use must use a local definition")
        item = schema.get("$defs", {}).get(reference.removeprefix("#/$defs/"))
    if not isinstance(item, dict) or item.get("type") != "object":
        raise InputError("CODEX_SCHEMA_INVALID", "codexSchema", "Scope use schema is missing")
    item_properties = item.get("properties")
    if not isinstance(item_properties, dict) or set(item_properties) != set(_USE_KEYS):
        raise InputError("CODEX_SCHEMA_INVALID", "codexSchema", "Scope use fields differ from the contract")
    for key in _USE_KEYS:
        if item_properties[key].get("type") != "string":
            raise InputError("CODEX_SCHEMA_INVALID", "codexSchema", f"Scope use {key} must be text")
    hints = properties["cardHints"]
    branch = next((item for item in hints.get("anyOf") or []
                   if isinstance(item, dict) and item.get("type") == "array"), None)
    if branch is None or branch.get("maxItems") != MAX_CARD_HINTS:
        raise InputError("CODEX_SCHEMA_INVALID", "codexSchema", "Card hint limit differs from the contract")
    hint = branch.get("items")
    if isinstance(hint, dict) and isinstance(hint.get("$ref"), str):
        hint = schema.get("$defs", {}).get(hint["$ref"].removeprefix("#/$defs/"))
    if not isinstance(hint, dict) or hint.get("type") != "object":
        raise InputError("CODEX_SCHEMA_INVALID", "codexSchema", "Card hint schema is missing")
    hint_properties = hint.get("properties")
    if not isinstance(hint_properties, dict) or set(hint_properties) != {"type", "table", "column"}:
        raise InputError("CODEX_SCHEMA_INVALID", "codexSchema", "Card hint fields differ from the contract")
    if tuple(hint_properties["type"].get("enum") or ()) != _CARD_HINT_TYPES:
        raise InputError("CODEX_SCHEMA_INVALID", "codexSchema", "Card hint types differ from the contract")
    return schema


def _validate_hints(hints: Any) -> None:
    if not isinstance(hints, list) or len(hints) > MAX_CARD_HINTS:
        raise InputError("CODEX_RESPONSE_INVALID", "cardHints", "Codex card hints are invalid")
    for index, hint in enumerate(hints):
        path = f"cardHints[{index}]"
        if not isinstance(hint, dict) or set(hint) != {"type", "table", "column"}:
            raise InputError("CODEX_RESPONSE_INVALID", path, "Codex card hint fields are invalid")
        if hint["type"] not in _CARD_HINT_TYPES:
            raise InputError("CODEX_RESPONSE_INVALID", path + ".type", "Codex card hint type is invalid")
        if not isinstance(hint["table"], str) or not hint["table"]:
            raise InputError("CODEX_RESPONSE_INVALID", path + ".table", "Codex card hint table is invalid")
        if hint["column"] is not None and (not isinstance(hint["column"], str) or not hint["column"]):
            raise InputError("CODEX_RESPONSE_INVALID", path + ".column", "Codex card hint column is invalid")


def _validate_response(response: Any) -> dict[str, Any]:
    """Enforce the closed response schema without trusting Codex output."""
    if not isinstance(response, dict) or set(response) not in ({"metric", "uses"},
                                                              {"metric", "uses", "cardHints"}):
        raise InputError("CODEX_RESPONSE_INVALID", "codex", "Codex scope must match the closed schema")
    metric = response["metric"]
    if not isinstance(metric, str) or not metric or len(metric) > MAX_SCOPE_METRIC_CHARS:
        raise InputError("CODEX_RESPONSE_INVALID", "metric", "Codex metric name is invalid")
    uses = response["uses"]
    if not isinstance(uses, list) or len(uses) > MAX_SCOPE_USES:
        raise InputError("CODEX_RESPONSE_INVALID", "uses", "Codex scope uses are invalid")
    for index, item in enumerate(uses):
        path = f"uses[{index}]"
        if not isinstance(item, dict) or set(item) != set(_USE_KEYS):
            raise InputError("CODEX_RESPONSE_INVALID", path, "Codex scope use fields are invalid")
        for key in _USE_KEYS:
            if not isinstance(item[key], str) or not item[key]:
                raise InputError("CODEX_RESPONSE_INVALID", path + "." + key, "Codex scope reference is invalid")
    if response.get("cardHints") is not None:
        _validate_hints(response["cardHints"])
    return response


class CodexProblemScopeRunner:
    """Return the structure-only problem scope from one isolated Codex call."""

    def __init__(self, *, timeout_seconds: int = 180,
                 workspace_manager: TempWorkspaceManager | None = None) -> None:
        self.timeout_seconds = timeout_seconds
        self.workspace_manager = workspace_manager

    def __call__(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self.propose(payload)

    def propose(self, payload: dict[str, Any]) -> dict[str, Any]:
        schema = _load_and_preflight_scope_schema()  # preflight before submitting any data
        executable = find_codex_executable()
        if not executable:
            raise InputError("CODEX_UNAVAILABLE", "codex", "Codex CLI is not available")
        instruction = PROMPT_INSTRUCTION + json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        with operation_workspace(self.workspace_manager, legacy_prefix="assistant-problem-scope-codex-") as folder:
            schema_file = folder / "problem_scope.schema.json"
            schema_file.write_text(json.dumps(schema, ensure_ascii=False), encoding="utf-8")
            try:
                result = run_structured_process(
                    executable, schema_file, instruction, cwd=folder,
                    timeout_seconds=self.timeout_seconds, process_runner=subprocess.run,
                )
            except subprocess.TimeoutExpired:
                raise InputError("CODEX_TIMEOUT", "codex", "Codex problem scoping timed out") from None
            except OSError:
                raise InputError("CODEX_UNAVAILABLE", "codex", "Could not start Codex CLI") from None
        if result.returncode:
            code, detail = classify_codex_failure(
                result.stderr,
                schema_detail="Codex rejected the problem-scope schema",
                failed_detail="Codex could not determine the problem scope",
            )
            raise InputError(code, "codex", detail)
        if len(result.stdout) > MAX_RESPONSE_CHARS:
            raise InputError("CODEX_RESPONSE_LIMIT", "codex", "Codex problem-scope response exceeded the limit")
        try:
            response = json.loads(result.stdout)
        except json.JSONDecodeError:
            raise InputError("CODEX_RESPONSE_INVALID", "codex", "Codex did not return JSON") from None
        return _validate_response(response)
