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


# ───────────────────────── 用户专栏 / 收藏夹列表 ─────────────────────────

def _user_articles(ad, mid, page: int = 1, page_size: int = 20) -> dict:
    """UP主专栏 / 笔记列表（匿名可用）。"""
    m = _num(mid)
    if not m:
        raise client.BiliError(f"mid 无效：{mid}", kind="not_found")
    pn = max(1, _num(page) or 1)
    ps = max(1, min(50, _num(page_size) or 20))
    d = client.get_json(
        f"{client.API}/x/space/article?mid={m}&pn={pn}&ps={ps}", ad.cookie).get("data") or {}
    items = []
    for a in d.get("articles") or []:
        if not isinstance(a, dict):
            continue
        aid = _num(a.get("id"))
        author = a.get("author") or {}
        cat = a.get("category")
        items.append({
            "id": aid,
            "title": _clean(a.get("title")),
            "summary": _clean(a.get("summary")),
            "banner": a.get("banner_url"),
            "category": cat.get("name") if isinstance(cat, dict) else None,
            "author": author.get("name"),
            "mid": _num(author.get("mid")),
            "published_at": _time(a.get("pub_time") or a.get("publish_time") or a.get("ctime")),
            "url": f"https://www.bilibili.com/read/cv{aid}" if aid else None,
        })
    return {
        "platform": ad.name, "mid": m, "page": pn, "page_size": ps,
        "total": _num(d.get("count")), "count": len(items), "items": items,
    }


def _user_fav_folders(ad, up_mid, page: int = 1, page_size: int = 20) -> dict:
    """UP主公开收藏夹列表（匿名可用）。"""
    m = _num(up_mid)
    if not m:
        raise client.BiliError(f"up_mid 无效：{up_mid}", kind="not_found")
    pn = max(1, _num(page) or 1)
    ps = max(1, min(50, _num(page_size) or 20))
    d = client.get_json(
        f"{client.API}/x/v3/fav/folder/created/list?up_mid={m}&pn={pn}&ps={ps}",
        ad.cookie).get("data") or {}
    items = []
    for f in d.get("list") or []:
        if not isinstance(f, dict):
            continue
        fid = _num(f.get("id") or f.get("fid"))
        upper = f.get("upper") or {}
        items.append({
            "id": fid,
            "fid": _num(f.get("fid")),
            "title": _clean(f.get("title")),
            "owner": {"mid": _num(upper.get("mid")) or m, "name": upper.get("name")},
            "media_count": _num(f.get("media_count")),
            "intro": _clean(f.get("intro")),
            "cover": f.get("cover"),
            "is_top": bool(f.get("is_top")),
            "created_at": _time(f.get("ctime")),
            "updated_at": _time(f.get("mtime")),
            "url": (f"https://space.bilibili.com/{m}/favlist?fid={fid}" if fid else None),
        })
    return {
        "platform": ad.name, "mid": m, "page": pn, "page_size": ps,
        "total": _num(d.get("count")), "has_more": bool(d.get("has_more")),
        "count": len(items), "items": items,
    }


# ───────────────────────── 专栏排行 / 每周热门系列 / 首页推荐 ─────────────────────────

def _article_rank(ad, limit: int = 20) -> dict:
    """专栏排行榜（匿名可用）：接口无参数，返回当前整张榜单。"""
    lim = max(1, min(200, _num(limit) or 20))
    raw = client.get_json(f"{client.API}/x/article/rank/list", ad.cookie).get("data") or []
    if isinstance(raw, dict):
        raw = raw.get("list") or []
    if not raw:
        raise client.BiliError("专栏排行榜为空", kind="not_found")
    items = []
    for i, a in enumerate(raw[:lim], 1):
        if not isinstance(a, dict):
            continue
        aid = _num(a.get("id"))
        author = a.get("author") or {}
        cat = a.get("category") or {}
        stats = a.get("stats") or {}
        images = a.get("image_urls") or []
        items.append({
            "rank": i,
            "id": f"cv{aid}" if aid else None,
            "aid": aid,
            "title": _clean(a.get("title")),
            "summary": _short(_clean(a.get("summary")), 200),
            "author": author.get("name") if isinstance(author, dict) else None,
            "mid": _num(author.get("mid")) if isinstance(author, dict) else None,
            "category": cat.get("name") if isinstance(cat, dict) else None,
            "cover": a.get("banner_url") or (images[0] if images else None),
            "published_at": _time(a.get("publish_time") or a.get("ctime")),
            "words": _num(a.get("words")),
            "stats": {
                "view": _num(stats.get("view")),
                "like": _num(stats.get("like")),
                "coin": _num(stats.get("coin")),
                "favorite": _num(stats.get("favorite")),
                "reply": _num(stats.get("reply")),
                "share": _num(stats.get("share")),
            },
            "url": f"https://www.bilibili.com/read/cv{aid}" if aid else None,
        })
    return {
        "platform": ad.name, "total": len(raw), "count": len(items), "items": items,
    }
