"""Scripted fake Power BI MCP server for flow_check (feature 014).

JSON-RPC 2.0 over stdio, one JSON message per line.  Twelve tools named
``fake_*`` mirror the twelve abstract adapter operations of the contract.
A scenario JSON file steers behaviour (extra windows, preexisting tables,
omitted tools, altered schemas, scripted DAX results/errors, refresh
failure, a tool or query that never answers, a call index that fails).
Every received request is appended
to the log file given by ``--log`` as one JSON line.  The process writes
nothing else and opens no network.  Standard library only.
"""
import argparse
import json
import sys

_VERSION = {"name": "fake-pbi-mcp", "version": "1.0.0"}

_OBJECT = {"type": "object", "additionalProperties": False}
_COLUMNS = {"type": "array",
            "items": {"type": "object", "additionalProperties": False,
                      "properties": {"name": {"type": "string"},
                                     "type": {"type": "string"}},
                      "required": ["name", "type"]}}


def _schema(properties, required=()):
    return {"type": "object", "properties": properties,
            "required": list(required), "additionalProperties": False}


_TOOLS = {
    "fake_list_instances": (_schema({}), lambda m, a: list(m["instances"])),
    "fake_connect": (_schema({"instanceId": {"type": "string"}},
                            ["instanceId"]),
                     lambda m, a: _connect(m, a)),
    "fake_read_model": (_schema({}), lambda m, a: _read_model(m)),
    "fake_set_annotation": (_schema({"key": {"type": "string"},
                                    "value": {"type": "string"}},
                                   ["key", "value"]),
                            lambda m, a: _set_annotation(m, a)),
    "fake_upsert_parameter": (_schema({"name": {"type": "string"},
                                      "value": {"type": ["string", "number",
                                                         "boolean"]}},
                                     ["name", "value"]),
                              lambda m, a: _upsert_param(m, a)),
    "fake_upsert_table": (_schema({"name": {"type": "string"},
                                  "mExpression": {"type": "string"},
                                  "columns": _COLUMNS},
                                 ["name", "mExpression", "columns"]),
                         lambda m, a: _upsert_table(m, a, "mExpression")),
    "fake_upsert_calculated_table": (_schema({"name": {"type": "string"},
                                             "daxExpression": {"type": "string"},
                                             "columns": _COLUMNS},
                                            ["name", "daxExpression",
                                             "columns"]),
                                     lambda m, a: _upsert_table(
                                         m, a, "daxExpression", calc=True)),
    "fake_mark_date_table": (_schema({"table": {"type": "string"},
                                     "column": {"type": "string"}},
                                    ["table", "column"]),
                             lambda m, a: _mark_date(m, a)),
    "fake_upsert_relationship": (_schema({"fromTable": {"type": "string"},
                                        "fromColumn": {"type": "string"},
                                        "toTable": {"type": "string"},
                                        "toColumn": {"type": "string"}},
                                       ["fromTable", "fromColumn", "toTable",
                                        "toColumn"]),
                                 lambda m, a: _upsert_rel(m, a)),
    "fake_refresh": (_schema({"tables": {"type": "array",
                                        "items": {"type": "string"}}},
                            ["tables"]),
                     lambda m, a: {"state": "refreshed"}),
    "fake_run_dax": (_schema({"query": {"type": "string"}}, ["query"]),
                     lambda m, a: _run_dax(m, a)),
    "fake_upsert_measure": (_schema({"table": {"type": "string"},
                                    "name": {"type": "string"},
                                    "expression": {"type": "string"}},
                                   ["table", "name", "expression"]),
                            lambda m, a: _upsert_measure(m, a)),
}


class ToolError(Exception):
    def __init__(self, message, kind=None, detail=None):
        super().__init__(message)
        self.kind = kind
        self.detail = detail


def _connect(model, args):
    if not any(inst["instanceId"] == args["instanceId"]
               for inst in model["instances"]):
        raise ToolError("unknown instance", "unknown_object")
    model["connected"] = args["instanceId"]
    return {"connected": args["instanceId"]}


def _read_model(model):
    return {"tables": [{k: t[k] for k in
                        ("name", "columns", "marked", "mExpression",
                         "daxExpression", "calculated", "preexisting",
                         "dateColumn")
                        if k in t}
                       for t in model["tables"]],
            "relationships": [dict(r) for r in model["relationships"]],
            "measures": [dict(x) for x in model["measures"]],
            "parameters": dict(model["parameters"]),
            "annotations": dict(model["annotations"])}


def _set_annotation(model, args):
    model["annotations"][args["key"]] = args["value"]
    return {}


def _upsert_param(model, args):
    model["parameters"][args["name"]] = args["value"]
    return {}


def _upsert_table(model, args, expr_key, calc=False):
    table = next((t for t in model["tables"] if t["name"] == args["name"]),
                 None)
    if table is None:
        table = {"name": args["name"], "calculated": calc, "marked": False}
        model["tables"].append(table)
    table[expr_key] = args[expr_key]
    table["columns"] = [dict(c) for c in args["columns"]]
    table["calculated"] = calc
    return {}


def _mark_date(model, args):
    table = next((t for t in model["tables"] if t["name"] == args["table"]),
                 None)
    if table is None:
        raise ToolError("no such table", "unknown_object")
    table["marked"] = True
    table["dateColumn"] = args["column"]
    return {}


def _upsert_rel(model, args):
    rel = {"fromTable": args["fromTable"], "fromColumn": args["fromColumn"],
           "toTable": args["toTable"], "toColumn": args["toColumn"]}
    if rel not in model["relationships"]:
        model["relationships"].append(rel)
    return {}


def _upsert_measure(model, args):
    measure = next((x for x in model["measures"]
                    if x["name"] == args["name"]), None)
    if measure is None:
        measure = {"name": args["name"]}
        model["measures"].append(measure)
    measure["table"] = args["table"]
    measure["expression"] = args["expression"]
    return {}


def _run_dax(model, args):
    query = args["query"]
    if query in model["daxErrors"]:
        scripted = model["daxErrors"][query]
        if isinstance(scripted, dict):
            raise ToolError("scripted DAX error", scripted.get("kind"),
                            scripted.get("message"))
        raise ToolError("scripted DAX error", scripted)
    if query in model["daxResults"]:
        return model["daxResults"][query]
    raise ToolError("no scripted result for this query", "other")


def _model(scenario):
    tables = []
    for item in scenario.get("preexistingTables") or []:
        entry = {"name": item["name"], "columns": item.get("columns") or [],
                 "marked": False, "preexisting": True}
        tables.append(entry)
    given = scenario.get("model") or {}
    for item in given.get("tables") or []:
        tables.append(dict(item))
    return {"instances": scenario["instances"]
            if "instances" in scenario else
            [{"instanceId": "inst_1", "title": "Sample.pbix"}],
            "connected": None, "tables": tables,
            "relationships": [dict(r)
                              for r in given.get("relationships") or []],
            "measures": [dict(x)
                         for x in given.get("measures") or []],
            "parameters": dict(given.get("parameters") or {}),
            "annotations": dict(given.get("annotations")
                                or scenario.get("annotations") or {}),
            "daxResults": dict(scenario.get("daxResults") or {}),
            "daxErrors": dict(scenario.get("daxErrors") or {}),
            "refreshError": scenario.get("refreshError"),
            "hangOn": scenario.get("hangOn"),
            "hangOnQueries": list(scenario.get("hangOnQueries") or []),
            "failOnCall": dict(scenario.get("failOnCall") or {}),
            "_call_counts": {}}


def _tools(scenario):
    omit = set(scenario.get("omitTools") or [])
    alter = set(scenario.get("alterSchemaOf") or [])
    tools = []
    for name, (schema, _handler) in _TOOLS.items():
        if name in omit or name.removeprefix("fake_") in omit:
            continue
        entry_schema = json.loads(json.dumps(schema))
        if name in alter or name.removeprefix("fake_") in alter:
            entry_schema["properties"]["__altered__"] = {"type": "string"}
        tools.append({"name": name, "inputSchema": entry_schema})
    return tools


def _respond(line, model, tools, scenario):
    try:
        request = json.loads(line)
    except ValueError:
        return {"jsonrpc": "2.0", "id": None,
                "error": {"code": -32700, "message": "parse error"}}
    method = request.get("method")
    req_id = request.get("id")
    params = request.get("params") or {}
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": req_id,
                "result": {"protocolVersion": "2024-11-05",
                           "serverInfo": _VERSION,
                           "capabilities": {"tools": {}}}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": tools}}
    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        known = next((t for t in tools if t["name"] == name), None)
        if known is None:
            return {"jsonrpc": "2.0", "id": req_id,
                    "error": {"code": -32602,
                              "message": "unknown tool"}}
        if name == model["hangOn"]:
            return None
        if name == "fake_run_dax" \
                and args.get("query") in model["hangOnQueries"]:
            return None
        counts = model["_call_counts"]
        counts[name] = counts.get(name, 0) + 1
        if counts[name] == model["failOnCall"].get(name):
            return {"jsonrpc": "2.0", "id": req_id,
                    "error": {"code": -32000,
                              "message": "scripted call failure"}}
        try:
            schema = known["inputSchema"]
            for key in schema.get("required", []):
                if key not in args:
                    raise ToolError(f"missing argument {key}")
            if name == "fake_refresh" and model["refreshError"]:
                raise ToolError("refresh failed", "other")
            result = _TOOLS[name][1](model, args)
        except ToolError as err:
            error = {"code": -32000, "message": "tool error"}
            data = {}
            if err.kind:
                data["kind"] = err.kind
            if err.detail:
                data["message"] = err.detail
            if data:
                error["data"] = data
            return {"jsonrpc": "2.0", "id": req_id, "error": error}
        except (TypeError, KeyError, ValueError):
            return {"jsonrpc": "2.0", "id": req_id,
                    "error": {"code": -32602, "message": "bad params"}}
        return {"jsonrpc": "2.0", "id": req_id,
                "result": {"content": [{"type": "text",
                                        "text": json.dumps(result)}]}}
    return {"jsonrpc": "2.0", "id": req_id,
            "error": {"code": -32601, "message": "method not found"}}


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--log")
    parser.add_argument("--scenario")
    args = parser.parse_args(argv)
    scenario = {}
    if args.scenario:
        with open(args.scenario, encoding="utf-8") as stream:
            scenario = json.load(stream)
    model = _model(scenario)
    tools = _tools(scenario)
    log = open(args.log, "a", encoding="utf-8") if args.log else None
    try:
        for line in sys.stdin:
            line = line.strip()
            if not line:
                continue
            if log is not None:
                try:
                    request = json.loads(line)
                except ValueError:
                    request = {}
                params = request.get("params") or {}
                log.write(json.dumps(
                    {"method": request.get("method"),
                     "tool": params.get("name"),
                     "params": params.get("arguments")},
                    ensure_ascii=False) + "\n")
                log.flush()
            reply = _respond(line, model, tools, scenario)
            if reply is not None:
                sys.stdout.write(json.dumps(reply, ensure_ascii=False) + "\n")
                sys.stdout.flush()
    finally:
        if log is not None:
            log.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
