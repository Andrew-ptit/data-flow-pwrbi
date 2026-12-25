"""CLI for the live Power BI integration: ``doctor`` | ``build`` | ``measures``.

    py -m pbip_assistant.powerbi.live doctor [--mapping fake] [--mcp <argv…>]

The MCP launch command comes from ``--mcp`` (everything after it is the
argument list) or the ``LDC_PBI_MCP_COMMAND`` environment variable (a JSON
list of arguments).  With neither, ``LD_PBI_MCP_MISSING`` and exit code 2.
``doctor`` is read-only: ``initialize``, ``tools/list``, and
``list_instances`` only when the chosen mapping verifies.  ``build`` runs
the eleven contract jobs and prints one line per job; ``measures`` runs
the step-10 propose/test/(approved)create pipeline and prints one line
per proposal.  ``--responder-file``/``--responder-log`` are hidden
scripted-stage parameters (a fixed responder replaces the AI adapter).
"""
import argparse
import json
import os
from pathlib import Path
import sys

from .adapter import OPS, load_mapping, schema_hash
from .build import build_model
from .mcp_client import LiveError, McpClient
from .measures import propose_measures


def _mcp_argv(args) -> list:
    if args.mcp:
        return list(args.mcp)
    raw = os.environ.get("LDC_PBI_MCP_COMMAND")
    if raw:
        try:
            parsed = json.loads(raw)
            if isinstance(parsed, list) \
                    and all(isinstance(item, str) for item in parsed):
                return parsed
        except ValueError:
            pass
    return []


def _doctor(args) -> int:
    argv = _mcp_argv(args)
    if not argv:
        print("LD_PBI_MCP_MISSING no MCP command "
              "(--mcp or LDC_PBI_MCP_COMMAND)")
        return 2
    try:
        client = McpClient(argv)
    except LiveError as err:
        print(f"{err.code} {err.detail}")
        return 2
    try:
        init = client.call_result("initialize")
        server = (init.get("serverInfo") or {}).get("name", "?")
        tools = (client.call_result("tools/list").get("tools") or [])
        print(f"server {server}")
        for tool in tools:
            print(f"tool {tool.get('name')} "
                  f"{schema_hash(tool.get('inputSchema') or {})}")
        try:
            mapping = load_mapping(args.mapping)
        except LiveError:
            mapping = None
        mapped_ops = (mapping.get("operations") or {}) if mapping else {}
        for op in OPS:
            print(f"op {op} "
                  f"{('-> ' + mapped_ops[op]['tool']) if op in mapped_ops else 'UNMAPPED'}")
        if mapping is None:
            print(f"mapping {args.mapping} unverified")
            return 2
        instances = client.call_result(
            "tools/call", {"name": mapped_ops["list_instances"]["tool"],
                           "arguments": {}}).get("content") or []
        listed = json.loads(instances[0]["text"]) if instances else []
        for inst in listed:
            print(f"instance {inst.get('instanceId')} {inst.get('title')}")
        return 0
    except LiveError as err:
        print(f"{err.code} {err.detail}")
        return 2
    finally:
        client.close()


def _build(args) -> int:
    argv = _mcp_argv(args)
    if not argv:
        print("LD_PBI_MCP_MISSING no MCP command "
              "(--mcp or LDC_PBI_MCP_COMMAND)")
        return 2
    try:
        outcome = build_model(args.clean, argv, mapping=args.mapping,
                              instance_id=args.instance,
                              timeout=args.timeout)
    except LiveError as err:
        print(f"{err.code} {err.detail}")
        return 2
    result = outcome["result"]
    for line in outcome["lines"]:
        print(" ".join(line))
    error = result.get("error")
    if error is not None:
        line = error["code"]
        if error.get("detail"):
            line += f" {error['detail']}"
        print(line)
    if args.json:
        Path(args.json).write_text(
            json.dumps(result, ensure_ascii=False, indent=1),
            encoding="utf-8")
    return outcome["exit"]


class _FileResponder:
    """Scripted responder for the scripted stage: ``{"responses":
    {"<prompt>": [<reply 1>, <reply 2>, …]}}``.  Call n for one prompt
    returns element n; running out of elements is an adapter error.
    Every received package is appended to ``--responder-log`` as one JSON
    line, so the check harness counts calls and inspects payloads.
    """

    def __init__(self, path: str, log_path: str | None) -> None:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        self._responses = (data or {}).get("responses") or {}
        self._counts: dict = {}
        self._log = open(log_path, "a", encoding="utf-8") \
            if log_path else None

    def __call__(self, payload: dict) -> dict:
        if self._log is not None:
            self._log.write(json.dumps(payload, ensure_ascii=False) + "\n")
            self._log.flush()
        prompt = payload.get("prompt")
        index = self._counts.get(prompt, 0)
        self._counts[prompt] = index + 1
        scripted = self._responses.get(prompt) or []
        if index >= len(scripted):
            raise LiveError("LD_MEASURE_RESPONDER_EXHAUSTED",
                            "no scripted response left")
        return scripted[index]

    def close(self) -> None:
        if self._log is not None:
            self._log.close()
            self._log = None


def _measures(args) -> int:
    argv = _mcp_argv(args)
    if not argv:
        print("LD_PBI_MCP_MISSING no MCP command "
              "(--mcp or LDC_PBI_MCP_COMMAND)")
        return 2
    responder = None
    try:
        if args.responder_file:
            responder = _FileResponder(args.responder_file,
                                       args.responder_log)
        else:
            # Real AI adapter: imported lazily so the scripted stage never
            # instantiates it.
            from pbip_assistant.adapters.codex.large_measures import \
                CodexLargeMeasureRunner
            responder = CodexLargeMeasureRunner()
        try:
            outcome = propose_measures(
                args.clean, argv, responder, mapping=args.mapping,
                instance_id=args.instance, approve=args.approve,
                timeout=args.timeout)
        except LiveError as err:
            print(f"{err.code} {err.detail}")
            return 2
    finally:
        if responder is not None:
            close = getattr(responder, "close", None)
            if close is not None:
                close()
    result = outcome["result"]
    for line in outcome["lines"]:
        print(" ".join(line))
    error = result.get("error")
    if error is not None:
        line = error["code"]
        if error.get("detail"):
            line += f" {error['detail']}"
        print(line)
    if args.json:
        Path(args.json).write_text(
            json.dumps(result, ensure_ascii=False, indent=1),
            encoding="utf-8")
    return outcome["exit"]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="py -m pbip_assistant.powerbi.live",
        description="Live Power BI over MCP (feature 014)")
    sub = parser.add_subparsers(dest="command", required=True)
    doctor = sub.add_parser("doctor", help="read-only MCP inspection")
    doctor.add_argument("--mapping", default="microsoft")
    doctor.add_argument("--mcp", nargs=argparse.REMAINDER, default=None)
    build = sub.add_parser("build", help="build the model over MCP")
    build.add_argument("--clean", required=True,
                       help="clean export directory (marker file)")
    build.add_argument("--mapping", default="microsoft")
    build.add_argument("--instance", default=None)
    build.add_argument("--json", default=None,
                       help="write the machine-readable result to FILE")
    build.add_argument("--timeout", type=float, default=30.0)
    build.add_argument("--mcp", nargs=argparse.REMAINDER, default=None)
    measures = sub.add_parser(
        "measures", help="propose, test and optionally create DAX measures")
    measures.add_argument("--clean", required=True,
                          help="clean export directory (marker file)")
    measures.add_argument("--mapping", default="microsoft")
    measures.add_argument("--instance", default=None)
    measures.add_argument("--approve", default=None,
                          help="'all' or a comma-separated name list")
    measures.add_argument("--json", default=None,
                          help="write the machine-readable result to FILE")
    measures.add_argument("--timeout", type=float, default=30.0)
    measures.add_argument("--responder-file", default=None,
                          help=argparse.SUPPRESS)
    measures.add_argument("--responder-log", default=None,
                          help=argparse.SUPPRESS)
    measures.add_argument("--mcp", nargs=argparse.REMAINDER, default=None)
    args = parser.parse_args(argv)
    if args.command == "doctor":
        return _doctor(args)
    if args.command == "build":
        return _build(args)
    return _measures(args)


if __name__ == "__main__":
    sys.exit(main())
