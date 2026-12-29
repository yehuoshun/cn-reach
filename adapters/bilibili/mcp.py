# -*- coding: utf-8 -*-
"""兼容入口：旧版 `python -m adapters.bilibili.mcp` 转发到统一 MCP server。

统一入口见 `adapters/mcp.py`：工具名已改为平台前缀（bilibili_* / heybox_*）。
"""
from __future__ import annotations

from adapters.mcp import (  # noqa: F401 —— 兼容旧导入路径
    DEFAULT_PROTOCOL_VERSION,
    SERVER_NAME,
    SERVER_VERSION,
    handle_message,
    main,
    serve,
    tool_list,
)

__all__ = [
    "DEFAULT_PROTOCOL_VERSION",
    "SERVER_NAME",
    "SERVER_VERSION",
    "handle_message",
    "main",
    "serve",
    "tool_list",
]

if __name__ == "__main__":
    raise SystemExit(main())
