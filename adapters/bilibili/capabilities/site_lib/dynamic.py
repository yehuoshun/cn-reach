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
from urllib.parse import quote


# ───────────────────────── 动态 ─────────────────────────

def _dyn_item(it: dict) -> dict:
    """polymer 动态流单项 → 一个带标题/正文/链接/计数/时间的扁平对象。"""
    mods = it.get("modules") or {}
    author = mods.get("module_author") or {}
    stat = mods.get("module_stat") or {}
    body = mods.get("module_dynamic") or {}
    major = body.get("major") or {}
    desc = (body.get("desc") or {}).get("text") or ""
    kind = it.get("type") or ""
    did = it.get("id_str") or ""

    title, url, bvid, cover = None, None, None, None
    if major.get("archive"):
        a = major["archive"]
        title, bvid, url = a.get("title"), a.get("bvid"), a.get("jump_url")
    elif major.get("article"):
        a = major["article"]
        title = a.get("title")
        url = a.get("jump_url") or (
            f"https://www.bilibili.com/read/cv{a['id']}" if a.get("id") else None)
    elif major.get("opus"):
        o = major["opus"]
        title, url = o.get("title") or o.get("summary"), o.get("jump_url")
    elif major.get("live"):
        live = major["live"]
        title, url, cover = live.get("title"), live.get("jump_url"), live.get("cover")
    elif major.get("pgc"):
        pgc = major["pgc"]
        title, url = pgc.get("title"), pgc.get("jump_url")
    elif major.get("draw"):
        imgs = major["draw"].get("items") or []
        cover = imgs[0].get("src") if imgs and isinstance(imgs[0], dict) else None

    text = _clean(desc)
    out = {
        "id": did,
        "type": kind,
        "kind": _DYN_KIND.get(kind, kind or "动态"),
        "author": author.get("name"),
        "mid": _num(author.get("mid")),
        "time": _time(author.get("pub_ts")) or _clip(author.get("publish_time")),
        "title": _short(_clean(title), 60) if title else _short(text, 60),
        "text": _short(text, 140),
        "url": _fix_url(url) or f"https://t.bilibili.com/{did}",
        "stats": {
            "like": _num((stat.get("like") or {}).get("count")),
            "comment": _num((stat.get("comment") or {}).get("count")),
            "forward": _num((stat.get("forward") or {}).get("count")),
        },
    }
    if bvid:
        out["bvid"] = bvid
    if cover:
        out["cover"] = cover
    return out


def _dynamic(ad, mid, offset="", limit=20) -> dict:
    """UP主动态流（polymer web-dynamic）。

    必须带 buvid3：拿不到指纹（ensure_buvid 失败）就会 -352 风控。
    offset 传上一页返回的 offset 做翻页，空串 = 从头。
    """
    mid, limit = int(mid), int(limit or 20)
    cookie = client.ensure_buvid(ad.cookie or "")
    url = (f"{client.API}/x/polymer/web-dynamic/v1/feed/space?host_mid={mid}"
           f"&offset={quote(str(offset or ''), safe='')}&timezone_offset=-480")
    try:
        resp = client.get_json(url, cookie)
    except client.BiliError as e:
        if e.code in _RISK_CODES or e.kind == "risk":
            raise client.BiliError(
                f"动态接口被风控（code={e.code}）：补 buvid3 cookie 或换出口 IP 再试",
                code=e.code, kind="risk") from e
        raise
    data = resp.get("data") or {}
    items = [_dyn_item(it) for it in (data.get("items") or []) if isinstance(it, dict)]
    items = items[: max(1, limit)]
    return {
        "platform": ad.name,
        "mid": mid,
        "count": len(items),
        "has_more": bool(data.get("has_more")),
        "offset": data.get("offset") or "",
        "url": f"https://space.bilibili.com/{mid}/dynamic",
        "items": items,
    }
