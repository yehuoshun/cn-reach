from __future__ import annotations
import re
import time
from html import unescape
from urllib.parse import quote
from ... import client
from ..spec import Capability, param
from ... import client
from .common import (
    BJ_OFFSET, BLOCK_RE, BLANK_RE, LIVE_API, PGC_PATH, SPACE_RE, TAG_RE,
    _DYN_KIND, _DM_PARAMS, _LIVE_STATUS, _RISK_CODES, _bj_time, _clean, _clip, _dur,
    _fix_url, _num, _short, _time, _video_item,
)


# ───────────────────────── 排行榜 / 热门 ─────────────────────────

def _ranking(ad, rid=0, limit=50) -> dict:
    """全站 / 分区排行榜。rid=0 为全站；limit 截断条数。"""
    rid = int(rid or 0)
    data = client.get_json(
        f"{client.API}/x/web-interface/ranking/v2?rid={rid}&type=all", ad.cookie
    ).get("data") or {}
    raw = data.get("list") or []
    if not raw:
        raise client.BiliError(f"排行榜没有数据：rid={rid}（分区号可能不存在）", kind="not_found")
    items = [_video_item(v) for v in raw[: max(1, int(limit or 0))]]
    return {
        "platform": ad.name,
        "rid": rid,
        "count": len(items),
        "note": data.get("note"),
        "items": items,
    }


def _popular(ad, page=1, page_size=20) -> dict:
    """综合热门。"""
    page, page_size = int(page or 1), int(page_size or 20)
    data = client.get_json(
        f"{client.API}/x/web-interface/popular?pn={page}&ps={page_size}", ad.cookie
    ).get("data") or {}
    raw = data.get("list") or []
    if not raw:
        raise client.BiliError("热门列表为空（接口异常或分页越界）", kind="not_found")
    return {
        "platform": ad.name,
        "page": page,
        "page_size": page_size,
        "count": len(raw),
        "no_more": bool(data.get("no_more")),
        "items": [_video_item(v) for v in raw],
    }
