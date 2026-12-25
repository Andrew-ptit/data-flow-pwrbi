"""One subprocess policy shared by the read-only structured Codex runners.

Callers retain prompt construction, preflight, response validation and public
error mapping. Injecting their process runner preserves local test seams.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
import subprocess
from typing import Any

from pbip_assistant.errors import InputError


def assert_closed_schema(schema: dict[str, Any]) -> None:
    """Reject any object node that is open or does not require every property.

    Codex validates the whole JSON Schema; this preflight enforces the
    Structured Outputs invariants so a drifted bundled schema fails before any
    data is submitted.
    """
    def walk(value: Any, location: str) -> None:
        if isinstance(value, dict):
            declared_type = value.get("type")
            is_object = declared_type == "object" or (
                isinstance(declared_type, list) and "object" in declared_type
            )
            if is_object or "properties" in value:
                properties = value.get("properties")
                required = value.get("required")
                if not is_object or not isinstance(properties, dict) or value.get("additionalProperties") is not False:
                    raise InputError(
                        "CODEX_SCHEMA_INVALID", "codexSchema",
                        f"Object schema at {location} must be closed",
                    )
                if not isinstance(required, list) or len(required) != len(set(required)) or set(required) != set(properties):
                    raise InputError(
                        "CODEX_SCHEMA_INVALID", "codexSchema",
                        f"Object schema at {location} must require every property",
                    )
            for key, item in value.items():
                walk(item, f"{location}.{key}")
        elif isinstance(value, list):
            for index, item in enumerate(value):
                walk(item, f"{location}[{index}]")

    walk(schema, "$")


def classify_codex_failure(stderr: str, *, schema_detail: str,
                           failed_detail: str) -> tuple[str, str]:
    """Classify Codex failures without returning or logging untrusted stderr."""
    message = stderr.casefold()
    if any(marker in message for marker in (
        "invalid_json_schema", "invalid schema for response_format", "invalid output schema",
        "additionalproperties", "additional properties",
    )):
        return "CODEX_SCHEMA_INVALID", schema_detail
    if any(marker in message for marker in (
        "not logged in", "login required", "authentication required", "unauthorized", "status 401", "http 401",
    )):
        return "CODEX_AUTH_REQUIRED", "Codex sign-in is required"
    if any(marker in message for marker in (
        "rate limit", "rate_limit", "too many requests", "status 429", "http 429", "usage limit",
    )):
        return "CODEX_RATE_LIMITED", "Codex rate limit was reached"
    return "CODEX_FAILED", failed_detail


def run_structured_process(
    executable: str, schema: Path, instruction: str, *, cwd: Path,
    timeout_seconds: int, process_runner: Callable[..., Any] | None = None,
) -> subprocess.CompletedProcess[str]:
    runner = process_runner if process_runner is not None else subprocess.run
    return runner(
        [
            executable, "exec", "--sandbox", "read-only", "--ephemeral",
            "--ignore-user-config", "--skip-git-repo-check",
            "--output-schema", str(schema), "-",
        ],
        input=instruction, text=True, encoding="utf-8", errors="replace",
        capture_output=True, cwd=str(cwd), timeout=timeout_seconds, check=False,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
