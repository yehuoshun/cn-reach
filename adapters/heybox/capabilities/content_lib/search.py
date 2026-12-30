from __future__ import annotations
from ... import client
from ...normalize import clean, game_of, post_item, topic_of, user_of
from .._shared import PLATFORM, clamp_limit, clamp_offset, image_url
from ..spec import Capability, param


# 只看实测稳定的三类；user / hashtag / mall 匿名下不稳定（易触发 show_captcha），不对外声明。
SEARCH_TYPES = ("general", "link", "game")
SEARCH_SORTS = ("default", "create_date", "award_num", "comment_num")
TIME_RANGES = ("7d", "30d", "180d", "360d")


def _search_item(item: dict) -> dict:
    """综合搜索条目：按 type 分派到各自的归一化函数。"""
    t = item.get("type") or ""
    info = item.get("info") if isinstance(item.get("info"), dict) else {}
    if t == "link":
        out = post_item(info)
        out["type"] = "link"
        return out
    if t == "game":
        out = game_of(info)
        out["type"] = "game"
        return out
    if t == "user":
        out = user_of(info)
        out["type"] = "user"
        return out
    if t == "hashtag":
        return {
            "type": "hashtag",
            "id": info.get("hashtag_id") or info.get("id") or info.get("tag_id"),
            "name": clean(info.get("name") or info.get("tag_name") or info.get("text")),
            "count": info.get("link_num") or info.get("use_num") or info.get("num"),
        }
    if t == "filter_tag":
        tags = []
        for tag in (info.get("filter_tags") or []):
            if isinstance(tag, dict):
                tags.append({
                    "text": clean(tag.get("text") or tag.get("name")),
                    "tag": tag.get("tag") or tag.get("value") or tag.get("filter_tag") or "",
                })
        return {"type": "filter_tag", "tags": tags}
    return {
        "type": t or "unknown",
        "title": clean(info.get("title") or info.get("name") or ""),
        "text": clean(info.get("text") or info.get("description") or info.get("desc") or "")[:200],
        "image": image_url(info.get("image") or info.get("icon") or info.get("img")),
        "url": info.get("url") or info.get("share_url") or info.get("link_url") or "",
    }


def _search(ad, keyword: str, search_type: str = "general", limit: int = 20,
            offset: int = 0, sort: str = "", time_range: str = "",
            game_type: str = "", filter_tag: str = "") -> dict:
    """关键词搜索（综合 / 帖子 / 游戏）。"""
    if search_type not in SEARCH_TYPES:
        raise ValueError(f"search_type 只能是 {' / '.join(SEARCH_TYPES)}")
    if sort and sort not in SEARCH_SORTS:
        raise ValueError(f"sort 只能是 {' / '.join(SEARCH_SORTS)} 之一（或留空）")
    if time_range and time_range not in TIME_RANGES:
        raise ValueError(f"time_range 只能是 {' / '.join(TIME_RANGES)} 之一（或留空）")
    limit = clamp_limit(limit, 20)
    offset = clamp_offset(offset)
    params = {
        "q": keyword, "search_type": search_type, "offset": offset, "limit": limit,
        "dw": 628, "is_pull_down": 1 if offset else 0,
    }
    if sort:
        params["sort_filter"] = sort
    if time_range:
        params["time_range"] = time_range
    if game_type:
        params["game_type"] = game_type
    if filter_tag:
        params["filter_tag"] = filter_tag
    res = client.get_result("/bbs/app/api/general/search/v1", params)
    raw = res.get("items") or []
    items = [_search_item(it) for it in raw[:limit] if isinstance(it, dict)]
    return {
        "platform": PLATFORM, "keyword": keyword, "search_type": search_type,
        "count": len(items), "has_more": len(raw) >= limit,
        "offset": offset, "items": items,
    }


def _suggest(ad, keyword: str, limit: int = 10) -> dict:
    """搜索框联想词。"""
    limit = clamp_limit(limit, 10)
    res = client.get_result("/bbs/app/api/search/suggestion/v2", {"q": keyword})
    items = []
    for s in (res.get("suggestions") or [])[:limit]:
        if isinstance(s, dict):
            items.append({
                "text": clean(s.get("text") or ""), "type": s.get("type") or "text",
                "desc": clean(s.get("desc") or ""), "image": image_url(s.get("img")),
            })
    return {"platform": PLATFORM, "keyword": keyword, "count": len(items), "items": items}


def _hot_search(ad, limit: int = 10) -> dict:
    """搜索页热搜词 / 推荐词。"""
    limit = clamp_limit(limit, 10)
    res = client.get_result("/bbs/app/api/search/welcome_page/v2")
    items = []
    for group in (res.get("Lists") or []):
        if not isinstance(group, dict):
            continue
        head = clean(group.get("head_text") or "")
        for it in (group.get("items") or []):
            if not isinstance(it, dict):
                continue
            rep = it.get("report") if isinstance(it.get("report"), dict) else {}
            items.append({
                "text": clean(it.get("text") or it.get("word") or it.get("name") or ""),
                "group": head, "is_hot": bool(group.get("is_hot")),
                "report_type": rep.get("type"), "report_id": rep.get("id"),
                "image": image_url(it.get("image")),
            })
    items = items[:limit]
    return {
        "platform": PLATFORM, "default_keyword": clean(res.get("default_q") or ""),
        "count": len(items), "items": items,
    }
