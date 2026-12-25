"""Live Power BI integration over an MCP server subprocess (feature 014).

Stdio JSON-RPC client plus a tool-mapping adapter: the core calls the
twelve abstract operations of the contract; the adapter maps each one to
the real tool names of the MCP server described by ``mappings/<name>.json``.
Only the scripted ``fake`` mapping ships now; the ``microsoft`` mapping
stays unverified until the real server is inspected (stage 014F).
"""
