# -*- coding: utf-8 -*-
"""cn-reach 单文件 CLI 的 PyInstaller 打包入口。

等价于 `python -m adapters.cli`（多平台统一入口）；放成独立脚本是因为 PyInstaller
直接以包内模块（adapters/cli.py）为脚本时，相对导入没有父包会失败。
"""
from __future__ import annotations

import sys

from adapters.cli import main

if __name__ == "__main__":
    sys.exit(main())
