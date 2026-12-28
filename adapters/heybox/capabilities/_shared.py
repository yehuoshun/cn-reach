# -*- coding: utf-8 -*-
"""能力模块共用的小工具：平台标记、分页参数校验、图片字段取值。"""
from __future__ import annotations

import json

PLATFORM = "heybox"
MAX_LIMIT = 50


def ensure_platform(out: dict) -> dict:
    """能力返回体必须带 platform；适配器已经带上的就不覆盖。"""
    if isinstance(out, dict):
        out.setdefault("platform", PLATFORM)
    return out


def int_val(value, name: str, lo: int, hi: int) -> int:
    """把参数收敛成 [lo, hi] 内的整数；非法值抛 ValueError（CLI 按 usage 错处理）。"""
    try:
        iv = int(value)
    except (TypeError, ValueError):
        raise ValueError(f"{name} 必须是整数") from None
    if iv < lo or iv > hi:
        raise ValueError(f"{name} 必须在 {lo}..{hi} 之间")
    return iv


def clamp_limit(value, default: int = 20) -> int:
    if value is None:
        return default
    return int_val(value, "limit", 1, MAX_LIMIT)


def clamp_offset(value) -> int:
    if value is None:
        return 0
    return int_val(value, "offset", 0, 1_000_000_000)


def image_url(img) -> str:
    """图片字段可能是字符串、{image:url} 或内嵌 JSON 的明暗双图，统一取一个 URL。"""
    if isinstance(img, dict):
        img = img.get("image") or img.get("url") or img.get("img") or ""
    if not isinstance(img, str):
        return ""
    s = img.strip()
    if s.startswith("{"):
        try:
            d = json.loads(s)
        except ValueError:
            return ""
        if isinstance(d, dict):
            return d.get("light") or d.get("dark") or d.get("image") or d.get("url") or ""
    return s
