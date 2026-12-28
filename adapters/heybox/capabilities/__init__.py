# -*- coding: utf-8 -*-
"""小黑盒能力注册表：把各模块声明的 CAPABILITIES 汇总成一张表。

模块分工：
  content —— 内容与社区（搜索 / 联想 / 热搜 / 首页流 / 轮播 / 社区树 / 板块流 / 相关推荐 / Wiki）
  games   —— 游戏（热门 / 详情 / 批量信息 / 简介 / 盒友评价）
  users   —— 用户（主页资料 / 投稿列表）
  matches —— 赛事（游戏列表 / 联赛 / 赛程）
"""
from __future__ import annotations

from . import content, games, matches, users
from .spec import Capability, Param, param

MODULES = (content, games, users, matches)

CAPABILITIES = {}
for _mod in MODULES:
    for _cap in getattr(_mod, "CAPABILITIES", ()):
        if not isinstance(_cap, Capability):
            raise TypeError(f"{_mod.__name__}: CAPABILITIES 里必须是 Capability")
        if _cap.name in CAPABILITIES:
            raise RuntimeError(f"能力重名：{_cap.name}")
        CAPABILITIES[_cap.name] = _cap


def get(name):
    try:
        return CAPABILITIES[name]
    except KeyError:
        raise KeyError(
            f"未知能力：{name}（可选：{', '.join(sorted(CAPABILITIES))}）") from None


def catalog():
    """能力清单（不含任何端点细节），给 CLI / doctor / 文档用。"""
    return [
        {
            "name": c.name,
            "summary": c.summary,
            "auth": c.auth,
            "params": [
                {"name": p.name, "type": p.type.__name__, "required": p.required,
                 "default": p.default}
                for p in c.params
            ],
        }
        for c in CAPABILITIES.values()
    ]
