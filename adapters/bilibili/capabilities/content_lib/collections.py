from __future__ import annotations
import json
import urllib.error
import urllib.parse
import urllib.request
from ... import client
from ...adapter import _bj_time, _clean, _ts
from ..spec import Capability, param
from .common import PLATFORM, _to_int, _ensure_platform, _view, _search, _video, _subtitle, _comments, _pages


# ───────────────────────── 合集 / 系列 ─────────────────────────


def _collection_entry(e: dict, kind: str, mid) -> dict | None:
    meta = e.get("meta") or {}
    cid = meta.get("season_id") if kind == "season" else meta.get("series_id")
    if not cid:
        return None
    return {
        "id": cid,
        "type": kind,
        "title": _clean(meta.get("title") or meta.get("name")),
        "cover": meta.get("cover") or None,
        "description": _clean(meta.get("description"))[:200],
        "total": _to_int(meta.get("total")),
        "mid": _to_int(meta.get("mid")) or _to_int(mid),
        "ptime": _bj_time(meta.get("ptime"), "%Y-%m-%d") if meta.get("ptime") else None,
        "url": f"https://space.bilibili.com/{mid}/lists/{cid}?type={kind}",
    }


def _collections(ad, mid: int, page: int = 1, page_size: int = 20,
                 limit: int = 20) -> dict:
    """UP主的合集 / 系列列表（匿名可用）。"""
    pn = max(1, int(page or 1))
    ps = max(1, min(50, int(page_size or 20)))
    lim = max(1, min(100, int(limit or 20)))
    q = urllib.parse.urlencode({"mid": mid, "page_num": pn, "page_size": ps})
    data = client.get_json(
        f"{client.API}/x/polymer/web-space/seasons_series_list?{q}", ad.cookie).get("data") or {}
    lists = data.get("items_lists") or {}
    pg = data.get("page") or {}
    items = []
    for kind, key in (("season", "seasons_list"), ("series", "series_list")):
        for e in lists.get(key) or []:
            row = _collection_entry(e, kind, mid)
            if row:
                items.append(row)
    if lim and len(items) > lim:
        items = items[:lim]
    return {"platform": PLATFORM, "mid": _to_int(mid), "page": pn, "page_size": ps,
            "total": _to_int(pg.get("total")),
            "count": len(items), "items": items}


def _collection_item(v: dict) -> dict | None:
    bv = v.get("bvid")
    if not bv:
        return None
    st = v.get("stat") or {}
    pub = v.get("pubdate") or 0
    return {
        "id": bv,
        "aid": v.get("aid"),
        "title": _clean(v.get("title")),
        "url": f"https://www.bilibili.com/video/{bv}",
        "cover": v.get("pic"),
        "duration": v.get("duration"),
        "pubdate": _bj_time(pub, "%Y-%m-%d") if pub else None,
        "stats": {"view": st.get("view"), "danmaku": st.get("danmaku")},
    }


def _collection_items(ad, mid: int, collection_id: int, kind: str = "season",
                      page: int = 1, page_size: int = 20) -> dict:
    """合集（season）/ 系列（series）里的视频列表（匿名可用）。"""
    k = str(kind or "season").strip().lower()
    if k in ("season", "seasons", "合集"):
        k = "season"
        q = urllib.parse.urlencode({
            "mid": mid, "season_id": collection_id, "sort_reverse": "false",
            "page_num": max(1, int(page or 1)),
            "page_size": max(1, min(50, int(page_size or 20))),
        })
        url = f"{client.API}/x/polymer/web-space/seasons_archives_list?{q}"
    elif k in ("series", "系列"):
        k = "series"
        q = urllib.parse.urlencode({
            "mid": mid, "series_id": collection_id, "only_normal": "true",
            "sort": "desc", "pn": max(1, int(page or 1)),
            "ps": max(1, min(50, int(page_size or 20))),
        })
        url = f"{client.API}/x/series/archives?{q}"
    else:
        raise client.BiliError(f"不支持的合集类型：{kind}（可选：season / series）", kind="api")
    pn = max(1, int(page or 1))
    ps = max(1, min(50, int(page_size or 20)))
    data = client.get_json(url, ad.cookie).get("data") or {}
    archives = data.get("archives") or []
    pg = data.get("page") or {}
    total = pg.get("total") if isinstance(pg, dict) else None
    if total is None:
        total = data.get("total")
    items = [row for row in (_collection_item(v) for v in archives) if row]
    return {"platform": PLATFORM, "mid": _to_int(mid), "kind": k,
            "collection_id": _to_int(collection_id), "page": pn, "page_size": ps,
            "total": _to_int(total), "count": len(items), "items": items}
