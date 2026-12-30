from __future__ import annotations
import json
import urllib.error
import urllib.parse
import urllib.request
from ... import client
from ...adapter import _bj_time, _clean, _ts
from ..spec import Capability, param


PLATFORM = "bilibili"


# ───────────────────────── 小工具 ─────────────────────────


def _to_int(val) -> int | None:
    """'1234' / 1234 → 1234；空值、布尔、非数字 → None。"""
    if val is None or val == "" or isinstance(val, bool):
        return None
    try:
        return int(str(val).strip())
    except (TypeError, ValueError):
        return None


def _ensure_platform(out: dict) -> dict:
    """能力返回体必须带 platform；适配器已经带上的就不覆盖。"""
    if isinstance(out, dict):
        out.setdefault("platform", PLATFORM)
    return out


def _view(ad, target: str) -> dict:
    """视频详情（走 adapter，避免和 adapter 里的归一化逻辑各写一套）。"""
    return ad.video(target) or {}


# ───────────────────────── 包装 adapter 的 4 个能力 ─────────────────────────


def _search(ad, keyword: str, page: int = 1, page_size: int = 20,
            order: str = "totalrank", limit: int = 20,
            search_type: str = "video") -> dict:
    """关键词搜索（实现在 adapter.search），支持视频 / 用户 / 直播 / 专栏 / 番剧 / 影视。"""
    return _ensure_platform(ad.search(keyword, page=page, page_size=page_size,
                                      order=order, limit=limit,
                                      search_type=search_type))


def _video(ad, target: str) -> dict:
    """视频详情（实现在 adapter.video）。"""
    return _ensure_platform(ad.video(target))


def _subtitle(ad, target: str, cid: int | None = None,
              max_chars: int | None = None) -> dict:
    """字幕（实现在 adapter.subtitles；无字幕时适配器自带简介+热评兜底）。"""
    return _ensure_platform(ad.subtitles(target, cid=cid, max_chars=max_chars))


def _comments(ad, target: str, limit: int = 20, sort: str = "hot") -> dict:
    """热评 / 最新评论（实现在 adapter.comments）。"""
    return _ensure_platform(ad.comments(target, limit=limit, sort=sort))


# ───────────────────────── 分P ─────────────────────────


def _pages(ad, target: str) -> dict:
    """分P 列表：cid / 标题 / 时长。cid 是播放、弹幕、字幕的唯一入口。"""
    v = _view(ad, target)
    items = []
    for i, p in enumerate(v.get("pages") or [], start=1):
        items.append({
            "index": i,
            "cid": _to_int(p.get("cid")),
            "part": p.get("part") or "",
            "duration": _to_int(p.get("duration")),
            "duration_hms": _ts(p.get("duration")),
        })
    if not items and _to_int(v.get("cid")):      # 兜底：pages 缺失时按单P 处理
        items = [{"index": 1, "cid": _to_int(v.get("cid")), "part": v.get("title") or "",
                  "duration": _to_int(v.get("duration")),
                  "duration_hms": _ts(v.get("duration"))}]
    return {"platform": PLATFORM, "id": v.get("id"), "aid": v.get("aid"),
            "count": len(items), "current": items[0]["cid"] if items else None,
            "items": items}
