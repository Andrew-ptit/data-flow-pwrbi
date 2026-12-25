"""Codex adapter for data-quality interpretation (feature 006, T623).

This module owns the advice schema preflight, prompt construction, failure
classification and response filtering that reach the Codex subprocess. The
bounded payload is built by the already-tested
`pbip_assistant.sources.assistant_quality_payload`; value-access authority,
profile binding and stored advice stay in `AssistantSessionStore`.

Patch seams are here. `find_codex_executable`, `subprocess.run` and
`_load_and_preflight_quality_schema` are resolved from this module's globals at
call time, so a test that replaces them must target
`pbip_assistant.adapters.codex.quality_advice`.
"""

from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess
from typing import Any

from pbip_assistant.adapters.codex.execution import (
    assert_closed_schema, classify_codex_failure, run_structured_process,
)
from pbip_assistant.codex_excel import MAX_RESPONSE_CHARS, find_codex_executable
from pbip_assistant.coordinator_runtime import TempWorkspaceManager, operation_workspace
from pbip_assistant.core.resources import schema_path
from pbip_assistant.errors import InputError
from pbip_assistant.sources.assistant_quality_payload import build_quality_payload


QUALITY_SCHEMA_PATH = schema_path("codex_quality_advice_response.schema.json")
PROMPT_INSTRUCTION = (
    "Bạn giải thích các phát hiện chất lượng dữ liệu cho người dùng nghiệp vụ. "
    "Chỉ tham chiếu findingId có trong gói; không bịa số liệu; "
    "không đề nghị tự sửa dữ liệu.\n\n"
)
FINDING_ID = re.compile(r"^dq_[0-9a-f]{24}$")
_ITEM_KEYS = ("findingId", "explanation", "suggestion", "question")


def _load_and_preflight_quality_schema(path: Path = QUALITY_SCHEMA_PATH) -> dict[str, Any]:
    """Fail closed before Codex sees data if the bundled output schema drifts."""
    try:
        schema = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise InputError(
            "CODEX_SCHEMA_INVALID", "codexSchema",
            "Data-quality advice schema is unavailable or invalid",
        ) from exc
    if not isinstance(schema, dict):
        raise InputError("CODEX_SCHEMA_INVALID", "codexSchema", "Advice schema must be an object")

    assert_closed_schema(schema)
    properties = schema.get("properties")
    if not isinstance(properties, dict) or set(properties) != {"summary", "items"}:
        raise InputError("CODEX_SCHEMA_INVALID", "codexSchema", "Advice schema fields differ from the contract")
    summary = properties["summary"]
    if summary.get("type") != "string" or summary.get("maxLength") != 800:
        raise InputError("CODEX_SCHEMA_INVALID", "codexSchema", "Advice summary limit differs from the contract")
    items = properties["items"]
    if items.get("type") != "array" or items.get("maxItems") != 20:
        raise InputError("CODEX_SCHEMA_INVALID", "codexSchema", "Advice item limit differs from the contract")
    item = items.get("items")
    if isinstance(item, dict) and isinstance(item.get("$ref"), str):
        reference = item["$ref"]
        if not reference.startswith("#/$defs/"):
            raise InputError("CODEX_SCHEMA_INVALID", "codexSchema", "Advice item must use a local definition")
        item = schema.get("$defs", {}).get(reference.removeprefix("#/$defs/"))
    if not isinstance(item, dict) or item.get("type") != "object":
        raise InputError("CODEX_SCHEMA_INVALID", "codexSchema", "Advice item schema is missing")
    item_properties = item.get("properties")
    if not isinstance(item_properties, dict) or set(item_properties) != set(_ITEM_KEYS):
        raise InputError("CODEX_SCHEMA_INVALID", "codexSchema", "Advice item fields differ from the contract")
    for key, limit in (("explanation", 600), ("suggestion", 600), ("question", 300)):
        if item_properties[key].get("type") != "string" or item_properties[key].get("maxLength") != limit:
            raise InputError("CODEX_SCHEMA_INVALID", "codexSchema", f"Advice {key} limit differs from the contract")
    finding_id = item_properties["findingId"]
    if finding_id.get("type") != "string" or finding_id.get("pattern") != FINDING_ID.pattern:
        raise InputError("CODEX_SCHEMA_INVALID", "codexSchema", "Advice findingId pattern differs from the contract")
    return schema


def _quality_failure_code(stderr: str) -> tuple[str, str]:
    """Classify Codex failures without returning or logging untrusted stderr."""
    return classify_codex_failure(
        stderr,
        schema_detail="Codex rejected the data-quality advice schema",
        failed_detail="Codex could not explain the data-quality findings",
    )


def _validate_response(response: Any) -> dict[str, Any]:
    """Enforce the closed response schema without trusting Codex output."""
    if not isinstance(response, dict) or set(response) != {"summary", "items"}:
        raise InputError("CODEX_RESPONSE_INVALID", "codex", "Codex advice must match the closed schema")
    summary = response["summary"]
    if not isinstance(summary, str) or len(summary) > 800:
        raise InputError("CODEX_RESPONSE_INVALID", "summary", "Codex advice summary is invalid")
    items = response["items"]
    if not isinstance(items, list) or len(items) > 20:
        raise InputError("CODEX_RESPONSE_INVALID", "items", "Codex advice items are invalid")
    for index, item in enumerate(items):
        path = f"items[{index}]"
        if not isinstance(item, dict) or set(item) != set(_ITEM_KEYS):
            raise InputError("CODEX_RESPONSE_INVALID", path, "Codex advice item fields are invalid")
        if not isinstance(item["findingId"], str) or not FINDING_ID.fullmatch(item["findingId"]):
            raise InputError("CODEX_RESPONSE_INVALID", path + ".findingId", "Codex advice findingId is invalid")
        for key, limit in (("explanation", 600), ("suggestion", 600), ("question", 300)):
            if not isinstance(item[key], str) or len(item[key]) > limit:
                raise InputError("CODEX_RESPONSE_INVALID", path + "." + key, "Codex advice text is invalid")
    return response


def _sent(payload: dict[str, Any]) -> dict[str, Any]:
    size = len(json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8"))
    return {
        "tables": [{"name": table["name"], "sentRows": table["sentRows"]} for table in payload["tables"]],
        "rows": sum(table["sentRows"] for table in payload["tables"]),
        "bytes": size,
        "truncatedByBudget": payload["truncatedByBudget"],
    }


def build_quality_advice(tables: list[dict], data_profile: dict, *, runner=None,
                         timeout_seconds: int = 180,
                         workspace_manager: TempWorkspaceManager | None = None) -> dict | None:
    """Build the bounded payload, call Codex once and keep only valid references.

    Returns `None` when no item survives and the summary is empty, which the
    contract treats as no advice at all (contract b §4).
    """
    payload = build_quality_payload(tables, data_profile)
    if runner is None:
        runner = CodexQualityAdviceRunner(
            timeout_seconds=timeout_seconds, workspace_manager=workspace_manager)
    response = _validate_response(runner.propose(payload))
    known = {finding["id"] for finding in data_profile["findings"]}
    seen: set[str] = set()
    items = []
    dropped = 0
    for item in response["items"]:
        identifier = item["findingId"]
        if identifier not in known or identifier in seen:
            dropped += 1
            continue
        seen.add(identifier)
        items.append({key: item[key] for key in _ITEM_KEYS})
    if not items and not response["summary"].strip():
        return None
    return {
        "schemaVersion": "1.0",
        "profileHash": data_profile["profileHash"],
        "summary": response["summary"],
        "items": items,
        "dropped": dropped,
        "sent": _sent(payload),
    }


class CodexQualityAdviceRunner:
    """Return a non-executable explanation from one isolated Codex call."""

    def __init__(self, *, timeout_seconds: int = 180,
                 workspace_manager: TempWorkspaceManager | None = None) -> None:
        self.timeout_seconds = timeout_seconds
        self.workspace_manager = workspace_manager

    def __call__(self, *, tables: list[dict], data_profile: dict) -> dict | None:
        return build_quality_advice(
            tables, data_profile, runner=self, timeout_seconds=self.timeout_seconds,
            workspace_manager=self.workspace_manager,
        )

    def propose(self, payload: dict[str, Any]) -> dict[str, Any]:
        schema = _load_and_preflight_quality_schema()  # preflight before submitting any data
        executable = find_codex_executable()
        if not executable:
            raise InputError("CODEX_UNAVAILABLE", "codex", "Codex CLI is not available")
        instruction = PROMPT_INSTRUCTION + json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        with operation_workspace(self.workspace_manager, legacy_prefix="assistant-quality-codex-") as folder:
            schema_file = folder / "quality_advice.schema.json"
            schema_file.write_text(json.dumps(schema, ensure_ascii=False), encoding="utf-8")
            try:
                result = run_structured_process(
                    executable, schema_file, instruction, cwd=folder,
                    timeout_seconds=self.timeout_seconds, process_runner=subprocess.run,
                )
            except subprocess.TimeoutExpired:
                raise InputError("CODEX_TIMEOUT", "codex", "Codex quality advice timed out") from None
            except OSError:
                raise InputError("CODEX_UNAVAILABLE", "codex", "Could not start Codex CLI") from None
        if result.returncode:
            code, detail = _quality_failure_code(result.stderr)
            raise InputError(code, "codex", detail)
        if len(result.stdout) > MAX_RESPONSE_CHARS:
            raise InputError("CODEX_RESPONSE_LIMIT", "codex", "Codex quality advice response exceeded the limit")
        try:
            response = json.loads(result.stdout)
        except json.JSONDecodeError:
            raise InputError("CODEX_RESPONSE_INVALID", "codex", "Codex did not return JSON") from None
        return _validate_response(response)
