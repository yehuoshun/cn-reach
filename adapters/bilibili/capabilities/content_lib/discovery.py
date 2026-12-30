from __future__ import annotations
import json
import urllib.error
import urllib.parse
import urllib.request
from ... import client
from ...adapter import _bj_time, _clean, _ts
from ..spec import Capability, param
from .common import PLATFORM, _to_int, _ensure_platform, _view, _search, _video, _subtitle, _comments, _pages


# ───────────────────────── 相关推荐 ─────────────────────────


def _related(ad, target: str, limit: int = 20) -> dict:
    """相关推荐视频。"""
    bvid = client.parse_bvid(target)
    data = client.get_json(
        f"{client.API}/x/web-interface/archive/related?bvid={bvid}", ad.cookie).get("data")
    if not isinstance(data, list) or not data:
        raise client.BiliError(f"没有相关推荐（视频不存在或接口异常）：{bvid}", kind="not_found")

    limit = max(0, _to_int(limit) or 20)
    items = []
    for v in data[:limit]:
        st = v.get("stat") or {}
        owner = v.get("owner") or {}
        pub = _to_int(v.get("pubdate"))
        items.append({
            "id": v.get("bvid"),
            "title": _clean(v.get("title")),
            "author": owner.get("name"),
            "url": f"https://www.bilibili.com/video/{v.get('bvid')}",
            "play": _to_int(st.get("view")),
            "danmaku": _to_int(st.get("danmaku")),
            "like": _to_int(st.get("like")),
            "duration": _to_int(v.get("duration")),
            "duration_hms": _ts(v.get("duration")),
            "pubdate": _bj_time(pub, "%Y-%m-%d") if pub else None,
        })
    return {"platform": PLATFORM, "id": bvid, "count": len(items), "items": items}


# ───────────────────────── 热搜 / 搜索联想 / 标签 ─────────────────────────


def _hot_search(ad, limit: int = 10) -> dict:
    """B站热搜榜。匿名可用，不依赖登录态。"""
    lim = max(1, min(50, int(limit or 10)))
    data = client.get_json(
        f"{client.API}/x/web-interface/search/square?limit={lim}", ad.cookie).get("data") or {}
    trending = data.get("trending") or {}
    rows = trending.get("list") or trending.get("top_list") or []
    items = []
    for it in rows[:lim]:
        kw = it.get("keyword")
        if not kw:
            continue
        items.append({
            "keyword": kw,
            "title": _clean(it.get("show_name") or kw),
            "heat_score": _to_int(it.get("heat_score")),
            "icon": it.get("icon") or None,
            "goto": it.get("goto") or None,
            "uri": it.get("uri") or None,
        })
    return {"platform": PLATFORM, "title": trending.get("title"),
            "trackid": trending.get("trackid"),
            "count": len(items), "items": items}


def _suggest(ad, keyword: str, limit: int = 10) -> dict:
    """搜索联想词。匿名可用，不依赖登录态。"""
    lim = max(1, min(20, int(limit or 10)))
    q = urllib.parse.urlencode({"term": keyword})
    resp = client.get_json(f"https://s.search.bilibili.com/main/suggest?{q}", ad.cookie)
    result = resp.get("result") or {}
    tags = result.get("tag") or []
    items = []
    for it in tags[:lim]:
        term = it.get("term") or it.get("value")
        if not term:
            continue
        items.append({
            "term": term,
            "value": it.get("value") or term,
            "name": _clean(it.get("name")) or term,
            "type": it.get("type") or None,
            "spid": it.get("spid"),
        })
    return {"platform": PLATFORM, "keyword": keyword,
            "count": len(items), "items": items}


def _tags(ad, target: str) -> dict:
    """视频标签列表：标签 id / 名称 / 分类 / 计数。匿名可用。"""
    bvid = client.parse_bvid(target)
    raw = client.get_json(
        f"{client.API}/x/tag/archive/tags?bvid={bvid}", ad.cookie).get("data") or []
    items = []
    for t in raw:
        cnt = t.get("count") or {}
        ctime = t.get("ctime")
        items.append({
            "id": _to_int(t.get("tag_id")),
            "name": _clean(t.get("tag_name")),
            "cover": t.get("cover") or None,
            "content": _clean(t.get("content")),
            "type": t.get("type"),
            "ctime": _bj_time(ctime, "%Y-%m-%d") if ctime else None,
            "count": {"view": _to_int(cnt.get("view")),
                      "use": _to_int(cnt.get("use")),
                      "atten": _to_int(cnt.get("atten"))},
            "likes": _to_int(t.get("likes")),
            "hates": _to_int(t.get("hates")),
            "is_atten": bool(t.get("is_atten")),
        })
    return {"platform": PLATFORM, "id": bvid, "count": len(items), "items": items}
