# -*- coding: utf-8 -*-
"""cn-reach 的 MCP（Model Context Protocol）stdio server —— 多平台统一入口。

用法: python -m adapters.mcp   （或 pip 安装后的 cn-reach-mcp）

stdin / stdout 逐行 JSON-RPC 2.0（MCP stdio transport，newline-delimited JSON）。
把每个平台的能力暴露为只读工具：工具名带平台前缀（<platform>_<capability>），
如 bilibili_search / heybox_search，避免不同平台的能力重名；
inputSchema 从各平台能力注册表自动生成，不另写一份清单。
"""
from __future__ import annotations

import json
import sys
from importlib import import_module
from typing import Any

from adapters import REGISTRY, get_adapter, list_adapters

SERVER_NAME = "cn-reach"
SERVER_VERSION = "0.2.0"
DEFAULT_PROTOCOL_VERSION = "2024-11-05"

_JSON_TYPES = {str: "string", int: "integer", bool: "boolean", float: "number"}


def _cap_table(platform: str) -> dict:
    """该平台的能力表 {名字: Capability}。"""
    pkg = REGISTRY[platform].split(":", 1)[0].rsplit(".", 1)[0]
    return import_module(f"{pkg}.capabilities").CAPABILITIES


def tool_specs() -> list[tuple[str, str, object]]:
    """(platform, 带前缀的工具名, capability) 列表；按平台注册顺序。"""
    rows = []
    for platform in list_adapters():
        for cap in _cap_table(platform).values():
            rows.append((platform, f"{platform}_{cap.name}", cap))
    return rows


def _resolve_tool(name: str):
    """按平台前缀找 (platform, capability)；找不到返回 None。"""
    for platform in list_adapters():
        prefix = platform + "_"
        if name.startswith(prefix):
            cap_name = name[len(prefix):]
            cap = _cap_table(platform).get(cap_name)
            if cap is not None:
                return platform, cap
    return None


def _input_schema(cap) -> dict:
    """Capability.params → MCP inputSchema（JSON Schema object）。"""
    props = {}
    for p in cap.params:
        item = {"type": _JSON_TYPES.get(p.type, "string"), "description": p.help or p.name}
        if p.default is not None:
            item["default"] = p.default
        props[p.name] = item
    schema = {"type": "object", "properties": props, "additionalProperties": False}
    required = [p.name for p in cap.params if p.required]
    if required:
        schema["required"] = required
    return schema


def tool_list() -> list[dict]:
    """MCP tools/list 的 tools：一个能力 = 一个只读工具（名字带平台前缀）。"""
    return [
        {
            "name": tool_name,
            "description": f"[{platform}] {cap.summary}",
            "inputSchema": _input_schema(cap),
            "annotations": {
                "readOnlyHint": not getattr(cap, "mutating", False),
                "destructiveHint": False,
                "idempotentHint": True,
                "openWorldHint": True,
            },
        }
        for platform, tool_name, cap in tool_specs()
    ]


def _text_result(text: str, is_error: bool = False) -> dict:
    return {"content": [{"type": "text", "text": text}], "isError": is_error}


def _call_tool(name: Any, arguments: Any) -> dict:
    target = _resolve_tool(name) if isinstance(name, str) else None
    if target is None:
        return _text_result(f"未知工具：{name}", True)
    if arguments is None:
        arguments = {}
    if not isinstance(arguments, dict):
        return _text_result("arguments 必须是 JSON 对象", True)
    platform, cap = target
    try:
        out = get_adapter(platform).call(cap.name, **arguments)
    except ValueError as e:
        return _text_result(f"[usage] {e}", True)
    except Exception as e:  # noqa: BLE001 —— 工具级异常按 MCP 的 isError 回，不拖死 server
        kind = getattr(e, "kind", None)
        if kind:
            return _text_result(f"[{kind}] {e}", True)
        return _text_result(f"[error] {e}", True)
    return _text_result(json.dumps(out, ensure_ascii=False, default=str))


def _error(req_id, code: int, message: str) -> dict:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def handle_message(msg: Any) -> dict | None:
    """处理一条 JSON-RPC 消息；通知（没有 id）返回 None。"""
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or "method" not in msg:
        return _error(None, -32600, "Invalid Request")
    req_id = msg.get("id")
    method = msg.get("method")
    params = msg.get("params") or {}
    if req_id is None:  # notification（notifications/initialized 等）不回包
        return None
    if not isinstance(params, dict):
        return _error(req_id, -32602, "params 必须是对象")
    if method == "initialize":
        pv = params.get("protocolVersion")
        result = {
            "protocolVersion": pv if isinstance(pv, str) and pv else DEFAULT_PROTOCOL_VERSION,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
            "instructions": (
                "cn-reach：多平台只读能力路由器（" + "、".join(list_adapters()) + "）。"
                "工具名带平台前缀（<platform>_<capability>），如 bilibili_search / "
                "heybox_search；工具名/参数与 cn-reach CLI 的 49 个能力一致。"
            ),
        }
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": tool_list()}
    elif method == "tools/call":
        result = _call_tool(params.get("name"), params.get("arguments"))
    else:
        return _error(req_id, -32601, f"Method not found: {method}")
    return {"jsonrpc": "2.0", "id": req_id, "result": result}


def serve(stdin=None, stdout=None) -> int:
    """逐行读 JSON-RPC 请求，逐行写回响应（MCP stdio transport）。"""
    stdin = sys.stdin if stdin is None else stdin
    stdout = sys.stdout if stdout is None else stdout
    for raw in stdin:
        line = raw.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError as e:
            resp = _error(None, -32700, f"Parse error: {e}")
        else:
            try:
                resp = handle_message(msg)
            except Exception as e:  # noqa: BLE001 —— 单条请求异常不能拖死整个 server
                resp = _error(msg.get("id") if isinstance(msg, dict) else None, -32603, str(e))
        if resp is not None:
            stdout.write(json.dumps(resp, ensure_ascii=False, separators=(",", ":")) + "\n")
            stdout.flush()
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] in ("-h", "--help"):
        print("cn-reach MCP stdio server（JSON-RPC 2.0，newline-delimited）")
        print("用法: cn-reach-mcp   （MCP 客户端用 command 直接拉起，无需参数）")
        print("环境变量: CNREACH_BILI_COOKIE / BILI_COOKIE_FILE")
        return 0
    if argv:
        print(f"cn-reach-mcp 不接受参数: {argv[0]}（-h 看用法）", file=sys.stderr)
        return 2
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8")
            except Exception:  # noqa: BLE001
                pass
    return serve()


if __name__ == "__main__":
    raise SystemExit(main())
