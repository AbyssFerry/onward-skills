"""Project-only stdio adapter for read-only queries to the Zotero desktop app."""
import json
import sys

import zotero_local as library


def number(minimum, maximum, default):
    return {"type": "integer", "minimum": minimum, "maximum": maximum, "default": default}


PAGE = {"start": number(0, 1_000_000, 0), "limit": number(1, 50, 10)}
KEY = {"type": "string", "pattern": "^[A-Z0-9]{8}$"}
READ_ONLY = {"readOnlyHint": True, "destructiveHint": False,
             "idempotentHint": True, "openWorldHint": False}
VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")


def tool(name, description, properties, fn, required=()):
    schema = {"type": "object", "properties": properties,
              "required": list(required), "additionalProperties": False}
    return {"name": name, "description": description, "inputSchema": schema,
            "annotations": READ_ONLY}, fn


TOOLS = [
    tool("library_status", "检测这台电脑的 Zotero 本地 API，不返回论文。", {}, library.status),
    tool("list_collections", "列出本机个人文库的分类名称、分类键和父分类。",
         {**PAGE, "limit": number(1, 50, 25)}, library.collections),
    tool("search_items", "在本机 Zotero 中查文献。query 可用标题或作者，collection 填分类键。两者都省略时分页浏览个人文库。",
         {**PAGE, "query": {"type": "string", "maxLength": 500},
          "collection": KEY}, library.search),
    tool("get_item", "用文献键读取题录、摘要与附件键。", {"key": KEY}, library.item, ("key",)),
    tool("read_fulltext", "用附件键分段读取本机已索引的论文文字。offset 和 length 以字符计，未索引的内容不可用。",
         {"key": KEY, "offset": number(0, 16_777_216, 0),
          "length": number(1, 12_000, 4000)}, library.fulltext, ("key",)),
]
HANDLERS = {spec["name"]: fn for spec, fn in TOOLS}


def reply(req):
    """Handle only the MCP lifecycle, ping and tool calls. Never accept a URL or command."""
    if not isinstance(req, dict) or req.get("jsonrpc") != "2.0":
        return failure(None, -32600, "Invalid request")
    if "id" not in req:
        return None
    rid, method = req["id"], req.get("method")
    params = req.get("params", {})
    if not isinstance(params, dict):
        return failure(rid, -32602, "Expected an object for params")
    if method == "initialize":
        requested = params.get("protocolVersion")
        result = {"protocolVersion": requested if requested in VERSIONS else VERSIONS[0],
                  "capabilities": {"tools": {"listChanged": False}},
                  "serverInfo": {"name": "zotero-local", "version": "1.0.0"}}
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": [spec for spec, _ in TOOLS]}
    elif method == "tools/call":
        name, args = params.get("name"), params.get("arguments", {})
        if not isinstance(name, str) or name not in HANDLERS or not isinstance(args, dict):
            return failure(rid, -32602, "Unknown tool or invalid arguments")
        try:
            data = HANDLERS[name](**args)
        except TypeError:
            return failure(rid, -32602, "Check tool arguments")
        result = {"content": [{"type": "text", "text": json.dumps(data, ensure_ascii=False)}],
                  "isError": data.get("ok") is False}
    else:
        return failure(rid, -32601, "Method not found")
    return {"jsonrpc": "2.0", "id": rid, "result": result}


def failure(rid, code, message):
    return {"jsonrpc": "2.0", "id": rid, "error": {"code": code, "message": message}}


if __name__ == "__main__":
    for line in sys.stdin.buffer:
        try:
            message = json.loads(line)
        except (ValueError, RecursionError):
            response = failure(None, -32700, "Invalid JSON")
        else:
            try:
                response = reply(message)
            except Exception:
                response = failure(message.get("id") if isinstance(message, dict) else None,
                                   -32603, "Unexpected local client error")
        if response is not None:
            print(json.dumps(response, ensure_ascii=True), flush=True)
