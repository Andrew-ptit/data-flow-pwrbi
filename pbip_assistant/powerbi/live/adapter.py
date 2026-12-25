"""Tool-mapping adapter: the twelve abstract operations -> real MCP tools.

The mapping (``mappings/<name>.json``) binds every abstract operation to a
tool name, a parameter rename table and the SHA-256 of the tool's
``inputSchema`` in canonical JSON form (keys sorted, no whitespace,
``ensure_ascii=False``).  On connect the adapter compares ``tools/list``
with the mapping: a missing tool or a schema hash that differs raises
``LD_PBI_TOOL_MISMATCH`` naming the operation and the tool, and no
``tools/call`` is ever issued.  ``run_dax`` failures are classified into
``kind`` (``syntax`` / ``unknown_object`` / ``type`` / ``other``) without
leaking the raw server message.
"""
import hashlib
import json
from pathlib import Path

from .mcp_client import LiveError, McpClient

OPS = ("list_instances", "connect", "read_model", "set_annotation",
       "upsert_parameter", "upsert_table", "upsert_calculated_table",
       "mark_date_table", "upsert_relationship", "refresh", "run_dax",
       "upsert_measure")

DAX_KINDS = {"syntax", "unknown_object", "type", "other"}


def schema_hash(schema) -> str:
    canonical = json.dumps(schema, sort_keys=True, separators=(",", ":"),
                           ensure_ascii=False)
    return "sha256:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def load_mapping(name: str) -> dict:
    if not name.isidentifier():
        raise LiveError("LD_PBI_TOOL_MISMATCH", "bad mapping name")
    path = Path(__file__).resolve().parent / "mappings" / f"{name}.json"
    if not path.is_file():
        raise LiveError("LD_PBI_TOOL_MISMATCH",
                        f"mapping {name} is not verified")
    return json.loads(path.read_text(encoding="utf-8"))


class DaxError(LiveError):
    def __init__(self, kind: str) -> None:
        super().__init__("LD_PBI_DAX_ERROR", f"DAX error kind={kind}")
        self.kind = kind if kind in DAX_KINDS else "other"


class ToolMismatch(LiveError):
    def __init__(self, op: str, tool: str, why: str) -> None:
        super().__init__("LD_PBI_TOOL_MISMATCH", f"{op}->{tool}: {why}")
        self.operation = op
        self.tool = tool


class Adapter:
    """12 abstract operations over an :class:`McpClient`."""

    def __init__(self, argv, mapping: str = "microsoft",
                 timeout: float = 30.0) -> None:
        self._spec = (load_mapping(mapping).get("operations") or {})
        self.client = McpClient(argv, timeout)
        try:
            init = self.client.call_result("initialize")
            self.server_info = init.get("serverInfo") or {}
            tools = (self.client.call_result("tools/list")
                     .get("tools") or [])
        except BaseException:
            self.client.close()
            raise
        self._tools = {}
        for op in OPS:
            spec = self._spec.get(op)
            tool_name = (spec or {}).get("tool") or "<unmapped>"
            if spec is None:
                raise ToolMismatch(op, "<unmapped>", "no mapping")
            tool = next((t for t in tools if t.get("name") == tool_name),
                        None)
            if tool is None:
                raise ToolMismatch(op, tool_name, "tool missing")
            if schema_hash(tool.get("inputSchema") or {}) \
                    != spec.get("schemaHash"):
                raise ToolMismatch(op, tool_name, "schema hash differs")
            self._tools[op] = spec
        self.mapping = mapping

    def _invoke(self, op: str, timeout: float | None = None, **args) -> dict:
        spec = self._tools[op]
        renames = spec.get("params") or {}
        arguments = {renames.get(key, key): value
                     for key, value in args.items()}
        response = self.client.request(
            "tools/call", {"name": spec["tool"], "arguments": arguments},
            timeout)
        if "error" in response:
            if op == "run_dax":
                kind = ((response["error"].get("data") or {})
                        .get("kind") or "other")
                raise DaxError(kind)
            raise LiveError("LD_PBI_MCP_ERROR",
                            f"{op}->{spec['tool']} failed")
        content = ((response.get("result") or {}).get("content") or [])
        text = content[0].get("text", "{}") if content else "{}"
        try:
            return json.loads(text)
        except ValueError:
            return {}

    # -- the twelve abstract operations --------------------------------------

    def list_instances(self) -> list:
        return self._invoke("list_instances")

    def connect(self, instance_id: str) -> None:
        self._invoke("connect", instanceId=instance_id)

    def read_model(self) -> dict:
        return self._invoke("read_model")

    def set_annotation(self, key: str, value: str) -> None:
        self._invoke("set_annotation", key=key, value=value)

    def upsert_parameter(self, name: str, value) -> None:
        self._invoke("upsert_parameter", name=name, value=value)

    def upsert_table(self, name: str, m_expression: str, columns: list) -> None:
        self._invoke("upsert_table", name=name, mExpression=m_expression,
                     columns=columns)

    def upsert_calculated_table(self, name: str, dax_expression: str,
                                columns: list) -> None:
        self._invoke("upsert_calculated_table", name=name,
                     daxExpression=dax_expression, columns=columns)

    def mark_date_table(self, table: str, column: str) -> None:
        self._invoke("mark_date_table", table=table, column=column)

    def upsert_relationship(self, from_table: str, from_column: str,
                            to_table: str, to_column: str) -> None:
        self._invoke("upsert_relationship", fromTable=from_table,
                     fromColumn=from_column, toTable=to_table,
                     toColumn=to_column)

    def refresh(self, tables: list) -> dict:
        return self._invoke("refresh", tables=tables)

    def run_dax(self, query: str, timeout: float | None = None) -> dict:
        return self._invoke("run_dax", timeout=timeout, query=query)

    def upsert_measure(self, table: str, name: str, expression: str) -> None:
        self._invoke("upsert_measure", table=table, name=name,
                     expression=expression)

    # -- lifecycle ------------------------------------------------------------

    def close(self) -> None:
        self.client.close()

    def __enter__(self):
        return self

    def __exit__(self, *_exc) -> None:
        self.close()
