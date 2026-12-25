"""Codex adapter for step-6 value grouping (feature 013, T115).

Mirrors `adapters.codex.problem_scope`: a closed-schema preflight runs
before any data is submitted, the prompt only states the grouping task,
and the answer is re-validated in code without trusting Codex output.
The payload sent is exactly the `grouping/disclosure` package — the
column name, the distinct count and the per-value row counts; nothing
else leaves the machine.  Nothing here mutates session state.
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
from pbip_assistant.sources.stream.grouping import (
    GROUPING_LIMIT, MAX_GROUP_NAME_CHARS)


LARGE_GROUPING_SCHEMA_PATH = schema_path("codex_large_grouping_response.schema.json")
PROMPT_INSTRUCTION = (
    "Bạn gom các giá trị của một cột thành các nhóm có nghĩa. "
    "Chỉ trả về JSON theo schema; mỗi giá trị trong gói phải thuộc đúng "
    "một nhóm; không thêm giá trị mới, không bỏ giá trị; tên nhóm dài "
    "1-100 ký tự; không đề nghị thay đổi dữ liệu.\n\n"
)


def _load_and_preflight_grouping_schema(
        path: Path = LARGE_GROUPING_SCHEMA_PATH) -> dict[str, Any]:
    """Fail closed before Codex sees data if the bundled schema drifts."""
    try:
        schema = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise InputError(
            "CODEX_SCHEMA_INVALID", "codexSchema",
            "Grouping schema is unavailable or invalid",
        ) from exc
    if not isinstance(schema, dict):
        raise InputError("CODEX_SCHEMA_INVALID", "codexSchema",
                         "Grouping schema must be an object")
    assert_closed_schema(schema)
    properties = schema.get("properties")
    if not isinstance(properties, dict) or set(properties) != {"groups"}:
        raise InputError("CODEX_SCHEMA_INVALID", "codexSchema",
                         "Grouping schema fields differ from the contract")
    groups = properties["groups"]
    if groups.get("type") != "array" or groups.get("maxItems") != GROUPING_LIMIT:
        raise InputError("CODEX_SCHEMA_INVALID", "codexSchema",
                         "Grouping limit differs from the contract")
    item = groups.get("items")
    if isinstance(item, dict) and isinstance(item.get("$ref"), str):
        reference = item["$ref"]
        if not reference.startswith("#/$defs/"):
            raise InputError("CODEX_SCHEMA_INVALID", "codexSchema",
                             "Grouping item must use a local definition")
        item = schema.get("$defs", {}).get(reference.removeprefix("#/$defs/"))
    if not isinstance(item, dict) or item.get("type") != "object":
        raise InputError("CODEX_SCHEMA_INVALID", "codexSchema",
                         "Grouping item schema is missing")
    item_properties = item.get("properties")
    if not isinstance(item_properties, dict) or set(item_properties) != {"name", "values"}:
        raise InputError("CODEX_SCHEMA_INVALID", "codexSchema",
                         "Grouping item fields differ from the contract")
    name = item_properties["name"]
    if name.get("type") != "string" or name.get("maxLength") != MAX_GROUP_NAME_CHARS:
        raise InputError("CODEX_SCHEMA_INVALID", "codexSchema",
                         "Grouping name limit differs from the contract")
    values = item_properties["values"]
    if values.get("type") != "array" \
            or (values.get("items") or {}).get("type") != "string":
        raise InputError("CODEX_SCHEMA_INVALID", "codexSchema",
                         "Grouping values must be a string list")
    return schema


def _validate_response(response: Any) -> dict[str, Any]:
    """Enforce the closed response schema without trusting Codex output."""
    if not isinstance(response, dict) or set(response) != {"groups"} \
            or not isinstance(response["groups"], list) \
            or len(response["groups"]) > GROUPING_LIMIT:
        raise InputError("CODEX_RESPONSE_INVALID", "codex",
                         "Codex grouping must match the closed schema")
    for index, entry in enumerate(response["groups"]):
        path = f"groups[{index}]"
        if not isinstance(entry, dict) or set(entry) != {"name", "values"}:
            raise InputError("CODEX_RESPONSE_INVALID", path,
                             "Codex grouping fields are invalid")
        if not isinstance(entry["name"], str) \
                or not 1 <= len(entry["name"]) <= MAX_GROUP_NAME_CHARS:
            raise InputError("CODEX_RESPONSE_INVALID", path + ".name",
                             "Codex group name is invalid")
        if not isinstance(entry["values"], list) \
                or not all(isinstance(value, str) for value in entry["values"]):
            raise InputError("CODEX_RESPONSE_INVALID", path + ".values",
                             "Codex group values are invalid")
    return response


class CodexLargeGroupingRunner:
    """Return the validated grouping proposal of one isolated Codex call."""

    def __init__(self, *, timeout_seconds: int = 180,
                 workspace_manager: TempWorkspaceManager | None = None) -> None:
        self.timeout_seconds = timeout_seconds
        self.workspace_manager = workspace_manager

    def __call__(self, payload: dict[str, Any]) -> dict[str, Any]:
        return self.propose(payload)

    def propose(self, payload: dict[str, Any]) -> dict[str, Any]:
        schema = _load_and_preflight_grouping_schema()  # preflight before data
        executable = find_codex_executable()
        if not executable:
            raise InputError("CODEX_UNAVAILABLE", "codex", "Codex CLI is not available")
        instruction = PROMPT_INSTRUCTION + json.dumps(payload, ensure_ascii=False,
                                                    separators=(",", ":"))
        with operation_workspace(self.workspace_manager,
                                 legacy_prefix="assistant-large-grouping-codex-") as folder:
            schema_file = folder / "large_grouping.schema.json"
            schema_file.write_text(json.dumps(schema, ensure_ascii=False), encoding="utf-8")
            try:
                result = run_structured_process(
                    executable, schema_file, instruction, cwd=folder,
                    timeout_seconds=self.timeout_seconds, process_runner=subprocess.run,
                )
            except subprocess.TimeoutExpired:
                raise InputError("CODEX_TIMEOUT", "codex",
                                 "Codex grouping timed out") from None
            except OSError:
                raise InputError("CODEX_UNAVAILABLE", "codex",
                                 "Could not start Codex CLI") from None
        if result.returncode:
            code, detail = classify_codex_failure(
                result.stderr,
                schema_detail="Codex rejected the grouping schema",
                failed_detail="Codex could not propose a grouping",
            )
            raise InputError(code, "codex", detail)
        if len(result.stdout) > MAX_RESPONSE_CHARS:
            raise InputError("CODEX_RESPONSE_LIMIT", "codex",
                             "Codex grouping response exceeded the limit")
        try:
            response = json.loads(result.stdout)
        except json.JSONDecodeError:
            raise InputError("CODEX_RESPONSE_INVALID", "codex",
                             "Codex did not return JSON") from None
        return _validate_response(response)
