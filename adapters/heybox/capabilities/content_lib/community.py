from __future__ import annotations
from ... import client
from ...normalize import clean, game_of, post_item, topic_of, user_of
from .._shared import PLATFORM, clamp_limit, clamp_offset, image_url
from ..spec import Capability, param


def _feed(ad, limit: int = 20, offset: int = 0) -> dict:
    """首页推荐流（实测 10 条/页，offset 翻页）。"""
    limit = clamp_limit(limit, 20)
    offset = clamp_offset(offset)
    res = client.get_result("/bbs/app/feeds", {"offset": offset, "pull": 0, "dw": 604})
    raw = res.get("links") or []
    items = [post_item(x) for x in raw[:limit] if isinstance(x, dict)]
    return {
        "platform": PLATFORM, "count": len(items),
        "has_more": len(raw) >= min(limit, 10), "offset": offset, "items": items,
    }


def _banner(ad) -> dict:
    """社区轮播：热门板块 / 已订阅板块。"""
    res = client.get_result("/bbs/app/feeds/banner")
    tb = res.get("topic_banner") if isinstance(res.get("topic_banner"), dict) else {}
    items = []
    for group in ("top_topics", "subscribed_topics"):
        for t in (tb.get(group) or []):
            if isinstance(t, dict):
                item = topic_of(t)
                item["group"] = group
                items.append(item)
    return {"platform": PLATFORM, "count": len(items), "items": items}


def _topic_categories(ad) -> dict:
    """社区树：近期热门 / 为你推荐 / 我的偏好 三组板块。"""
    res = client.get_result("/bbs/app/topic/categories")
    groups = []
    items = []
    for key in ("latest_hot_topics", "recommend_for_user_topics", "subscribed_topics"):
        g = res.get(key) if isinstance(res.get(key), dict) else {}
        children = [topic_of(t) for t in (g.get("children") or []) if isinstance(t, dict)]
        for c in children:
            c["group"] = key
            items.append(c)
        groups.append({"key": key, "name": g.get("name"), "count": len(children)})
    return {"platform": PLATFORM, "count": len(items), "groups": groups, "items": items}


def _topic_menu(ad, topic_id: int) -> dict:
    """板块详情页顶部菜单（游戏 / 社区 / 头条等入口）。"""
    res = client.get_result("/bbs/app/topic/menu", {"topic_id": topic_id})
    menus = []
    for m in (res.get("menu") or []):
        if isinstance(m, dict):
            menus.append({
                "menu_id": m.get("menu_id"), "title": clean(m.get("title") or ""),
                "type": m.get("type"), "appid": m.get("appid"), "topic_id": m.get("topic_id"),
            })
    topic = res.get("topic")
    return {
        "platform": PLATFORM, "topic_id": topic_id,
        "topic": topic_of(topic) if isinstance(topic, dict) else None,
        "count": len(menus), "items": menus,
    }


def _topic_feeds(ad, topic_id: int, limit: int = 20, offset: int = 0,
                 sort: str = "") -> dict:
    """板块帖子流；sort 取板块返回的 sort_filter key（如 hot-rank），留空用接口默认。"""
    limit = clamp_limit(limit, 20)
    offset = clamp_offset(offset)
    params = {"topic_id": topic_id, "offset": offset, "limit": limit}
    if sort:
        params["sort_filter"] = sort
    res = client.get_result("/bbs/app/topic/feeds", params)
    raw = res.get("links") or []
    items = [post_item(x) for x in raw[:limit] if isinstance(x, dict)]
    sorts = [
        {"key": s.get("key"), "text": clean(s.get("text") or "")}
        for s in (res.get("sort_filter") or []) if isinstance(s, dict)
    ]
    return {
        "platform": PLATFORM, "topic_id": topic_id, "count": len(items),
        "has_more": bool(raw) and len(raw) >= limit,
        "sort_options": sorts, "items": items,
    }


def _related(ad, link_id: str, limit: int = 10) -> dict:
    """帖子底部相关推荐：相似帖子 + 相关社区。"""
    limit = clamp_limit(limit, 10)
    res = client.get_result("/bbs/app/link/related/recommend_web", {"link_id": link_id})
    rl = res.get("related_links") if isinstance(res.get("related_links"), dict) else {}
    rt = res.get("related_topics") if isinstance(res.get("related_topics"), dict) else {}
    items = []
    for x in (rl.get("link_infos") or [])[:limit]:
        if isinstance(x, dict):
            it = post_item(x)
            it["type"] = "link"
            items.append(it)
    for x in (rt.get("topic_infos") or [])[:limit]:
        if isinstance(x, dict):
            it = topic_of(x)
            it["type"] = "topic"
            items.append(it)
    return {"platform": PLATFORM, "link_id": link_id, "count": len(items), "items": items}


def _wiki_search(ad, keyword: str, limit: int = 20, offset: int = 0) -> dict:
    """Wiki（攻略站）搜索。"""
    limit = clamp_limit(limit, 20)
    offset = clamp_offset(offset)
    res = client.get_result("/wiki/search", {"q": keyword, "offset": offset, "limit": limit})
    raw = res.get("wiki_infos") or []
    items = []
    for w in raw[:limit]:
        if isinstance(w, dict):
            items.append({
                "wiki_id": w.get("wiki_id"), "appid": w.get("appid"), "name": w.get("name"),
                "icon": w.get("icon"), "head_image": w.get("head_image"),
                "game_type": w.get("game_type"), "article_num": w.get("article_num"),
                "edit_num": w.get("edit_num"), "admin_num": w.get("admin_num"),
            })
    return {
        "platform": PLATFORM, "keyword": keyword, "count": len(items),
        "has_more": len(raw) >= limit, "offset": offset, "items": items,
    }
