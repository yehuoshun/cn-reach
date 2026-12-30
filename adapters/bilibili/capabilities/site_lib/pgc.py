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


# ───────────────────────── 番剧 / 影视 ─────────────────────────

def _season(ad, season_id=None, ep_id=None) -> dict:
    """番剧 / 影视季信息。

    PGC 接口把数据放在 **result**（不是 data），这一点和 web-interface 系列不一样。
    season_id 与 ep_id 二选一即可。
    """
    if season_id:
        q, sid = f"season_id={int(season_id)}", int(season_id)
    elif ep_id:
        q, sid = f"ep_id={int(ep_id)}", None
    else:
        raise client.BiliError("season 需要 season_id 或 ep_id 之一", kind="api")

    resp = client.get_json(f"{client.API}{PGC_PATH}?{q}", ad.cookie)
    d = resp.get("result") or resp.get("data") or {}
    if not d:
        raise client.BiliError(f"番剧不存在或不可见：{q}", kind="not_found")

    eps = []
    for e in d.get("episodes") or []:
        eid = e.get("ep_id") or e.get("id")
        ms = _num(e.get("duration")) or 0
        eps.append({
            "ep_id": eid,
            "title": e.get("title"),
            "long_title": e.get("long_title"),
            "pubdate": _time(e.get("pub_time")),
            "duration": ms // 1000 if ms else None,
            "duration_hms": _dur(ms // 1000) if ms else None,
            "bvid": e.get("bvid"),
            "url": f"https://www.bilibili.com/bangumi/play/ep{eid}" if eid else None,
        })

    pub = d.get("publish") or {}
    stat = d.get("stat") or {}
    rating = d.get("rating") or {}
    up = d.get("up_info") or {}
    return {
        "platform": ad.name,
        "season_id": d.get("season_id") or sid,
        "title": d.get("season_title") or d.get("title"),
        "type": d.get("type"),
        "total": _num(d.get("total")),
        "status": (d.get("new_ep") or {}).get("desc"),
        "finished": bool(pub.get("is_finish")),
        "pub_time": _clip(pub.get("pub_time")),
        "rating": {"score": rating.get("score"), "count": _num(rating.get("count"))},
        "stats": {
            "view": _num(stat.get("views")),
            "danmaku": _num(stat.get("danmakus")),
            "favorite": _num(stat.get("favorites")),
            "coin": _num(stat.get("coins")),
            "like": _num(stat.get("likes")),
            "reply": _num(stat.get("reply")),
            "share": _num(stat.get("share")),
            "follow": stat.get("follow_text"),
        },
        "areas": [a.get("name") for a in (d.get("areas") or []) if isinstance(a, dict) and a.get("name")],
        "styles": [s.get("name") for s in (d.get("styles") or []) if isinstance(s, dict) and s.get("name")],
        "up": {"mid": up.get("mid"), "name": up.get("uname"), "avatar": up.get("avatar")},
        "url": _fix_url(d.get("link")) or (
            f"https://www.bilibili.com/bangumi/play/ss{sid}" if sid else None),
        "count": len(eps),
        "episodes": eps,
    }



# ───────────────────────── 番剧时间表 / 排行榜 ─────────────────────────

_TIMELINE_TYPES = {1: "番剧", 2: "国创", 3: "电影", 4: "电视剧", 5: "纪录片", 6: "动画"}


def _bangumi_timeline(ad, types: int = 1, before: int = 3, after: int = 3) -> dict:
    """番剧时间表：按日期列出每天更新 / 开播的番剧（匿名可用）。"""
    t = _num(types) or 1
    b = max(0, min(10, _num(before) if before is not None else 3))
    a = max(0, min(10, _num(after) if after is not None else 3))
    resp = client.get_json(
        f"{client.API}/pgc/web/timeline?types={t}&before={b}&after={a}", ad.cookie)
    days_out, total = [], 0
    for d in resp.get("result") or []:
        if not isinstance(d, dict):
            continue
        eps = []
        for e in d.get("episodes") or []:
            if not isinstance(e, dict):
                continue
            ep_id = e.get("episode_id")
            eps.append({
                "episode_id": _num(ep_id),
                "season_id": _num(e.get("season_id")),
                "title": _clean(e.get("title")),
                "pub_index": e.get("pub_index"),
                "pub_time": e.get("pub_time"),
                "published_at": _time(e.get("pub_ts")),
                "cover": e.get("cover"),
                "url": (f"https://www.bilibili.com/bangumi/play/ep{ep_id}"
                        if ep_id else None),
            })
        total += len(eps)
        days_out.append({
            "date": d.get("date"),
            "date_ts": _num(d.get("date_ts")),
            "weekday": d.get("day_of_week"),
            "is_today": bool(d.get("is_today")),
            "count": len(eps),
            "episodes": eps,
        })
    return {
        "platform": ad.name, "types": t, "type_text": _TIMELINE_TYPES.get(t),
        "before": b, "after": a, "count": len(days_out),
        "episode_count": total, "days": days_out,
    }


def _bangumi_rank(ad, day: int = 3, season_type: int = 1, limit: int = 50) -> dict:
    """番剧排行榜（匿名可用）。"""
    d = _num(day) or 3
    st = _num(season_type) or 1
    lim = max(1, min(100, _num(limit) or 50))
    resp = client.get_json(
        f"{client.API}/pgc/season/rank/web/list?day={d}&season_type={st}", ad.cookie)
    lst = (resp.get("data") or {}).get("list") or []
    items = []
    for s in lst[:lim]:
        if not isinstance(s, dict):
            continue
        rating = s.get("rating")
        score = rating.get("score") if isinstance(rating, dict) else rating
        new_ep = s.get("new_ep")
        sid = s.get("season_id")
        items.append({
            "rank": _num(s.get("rank")),
            "season_id": _num(sid),
            "title": _clean(s.get("title")),
            "cover": s.get("cover"),
            "rating": score,
            "new_ep": (new_ep.get("desc") if isinstance(new_ep, dict) else new_ep),
            "desc": _clean(s.get("desc")),
            "badge": s.get("badge"),
            "stats": s.get("stat") or {},
            "url": _fix_url(s.get("url")) or (
                f"https://www.bilibili.com/bangumi/play/ss{sid}" if sid else None),
        })
    return {
        "platform": ad.name, "day": d, "season_type": st,
        "type_text": _TIMELINE_TYPES.get(st), "count": len(items), "items": items,
    }
