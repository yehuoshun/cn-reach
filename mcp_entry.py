# -*- coding: utf-8 -*-
"""cn-reach MCP 单文件版的 PyInstaller 入口。

等价于 `python -m adapters.mcp`（多平台统一入口）；与 cli_entry.py 同理，PyInstaller
直接以包内模块为脚本时相对导入会失败，所以放一个顶层入口。
"""
from __future__ import annotations

import sys

from adapters.mcp import main

if __name__ == "__main__":
    sys.exit(main())
