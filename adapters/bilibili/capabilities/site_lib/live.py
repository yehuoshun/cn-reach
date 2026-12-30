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


# ───────────────────────── 直播首页房间 ─────────────────────────


def _live_rooms(ad, limit: int = 20) -> dict:
    """直播首页房间列表（按分区聚合的推荐房间，匿名可用）。"""
    lim = max(1, min(50, _num(limit) or 20))
    d = client.get_json(
        f"{LIVE_API}/xlive/web-interface/v1/index/getList?platform=web",
        ad.cookie).get("data") or {}
    if not d:
        raise client.BiliError("直播首页列表为空", kind="not_found")
    sources = []
    for mod in d.get("room_list") or []:
        if isinstance(mod, dict):
            sources.extend(mod.get("list") or [])
    sources.extend(d.get("recommend_room_list") or [])
    items, seen = [], set()
    for r in sources:
        if not isinstance(r, dict):
            continue
        rid = _num(r.get("roomid"))
        if not rid or rid in seen:
            continue
        seen.add(rid)
        items.append({
            "room_id": rid,
            "title": _clean(r.get("title")),
            "uname": r.get("uname"),
            "cover": r.get("cover"),
            "online": _num(r.get("online")),
            "area": r.get("area_v2_name"),
            "parent_area": r.get("area_v2_parent_name"),
            "url": f"https://live.bilibili.com/{rid}",
        })
        if len(items) >= lim:
            break
    return {"platform": ad.name, "count": len(items), "items": items}


def _popular_series(ad, limit: int = 20) -> dict:
    """每周热门系列（每周必看）：按期数列出主题与期号（匿名可用）。"""
    lim = max(1, min(100, _num(limit) or 20))
    d = client.get_json(
        f"{client.API}/x/web-interface/popular/series/list", ad.cookie).get("data") or {}
    raw = d.get("list") or []
    if not raw:
        raise client.BiliError("每周热门系列列表为空", kind="not_found")
    items = []
    for s in raw[:lim]:
        if not isinstance(s, dict):
            continue
        num = _num(s.get("number"))
        items.append({
            "number": num,
            "name": _clean(s.get("name")),
            "subject": _clean(s.get("subject")),
            "status": _num(s.get("status")),
            "url": f"https://www.bilibili.com/v/popular/series?num={num}" if num else None,
        })
    return {
        "platform": ad.name, "total": len(raw), "count": len(items), "items": items,
    }


def _home_feed(ad, limit: int = 10) -> dict:
    """首页推荐流（匿名可用；每次返回会变化，只能当当下快照）。"""
    lim = max(1, min(30, _num(limit) or 10))
    d = client.get_json(
        f"{client.API}/x/web-interface/wbi/index/top/feed/rcmd"
        f"?ps={lim}&fresh_type=3&version=1", ad.cookie).get("data") or {}
    raw = d.get("item") or []
    if not raw:
        raise client.BiliError("首页推荐为空", kind="not_found")
    items = []
    for v in raw[:lim]:
        if not isinstance(v, dict):
            continue
        owner = v.get("owner") or {}
        st = v.get("stat") or {}
        bv = v.get("bvid") or ""
        reason = v.get("rcmd_reason")
        if isinstance(reason, dict):
            reason = reason.get("content") or reason.get("text")
        items.append({
            "id": bv or None,
            "aid": _num(v.get("id")),
            "title": _clean(v.get("title")),
            "author": owner.get("name"),
            "mid": _num(owner.get("mid")),
            "url": _fix_url(v.get("uri")) or (
                f"https://www.bilibili.com/video/{bv}" if bv else None),
            "cover": v.get("pic"),
            "duration": _num(v.get("duration")),
            "duration_hms": _dur(v.get("duration")),
            "pubdate": _time(v.get("pubdate")),
            "goto": v.get("goto"),
            "reason": _clean(reason) if reason else None,
            "stats": {
                "view": _num(st.get("view")),
                "like": _num(st.get("like")),
                "danmaku": _num(st.get("danmaku")),
                "vt": _num(st.get("vt")),
            },
        })
    return {"platform": ad.name, "count": len(items), "items": items}
