# -*- coding: utf-8 -*-
"""小黑盒匿名只读能力：内容与社区。

搜索 / 联想 / 热搜 / 首页流 / 轮播 / 社区树 / 板块菜单 / 板块流 / 相关推荐 / Wiki 搜索。
全部为匿名即可访问的公开只读接口，auth=False；不发送任何登录态字段。
"""
from __future__ import annotations

from .. import client
from ..normalize import clean, game_of, post_item, topic_of, user_of
from ._shared import PLATFORM, clamp_limit, clamp_offset, ensure_platform, image_url
from .spec import Capability, param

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


CAPABILITIES = (
    Capability(
        "search", "关键词搜索：综合 / 帖子 / 游戏（可筛排序、时间、游戏类型、筛选词）", _search,
        params=(
            param("keyword", required=True, help="搜索关键词"),
            param("search_type", default="general", help="general / link / game"),
            param("limit", int, default=20, help="每页条数 1..50"),
            param("offset", int, default=0, help="偏移，翻页用"),
            param("sort", default="", help="default / create_date / award_num / comment_num"),
            param("time_range", default="", help="仅帖子生效：7d / 30d / 180d / 360d"),
            param("game_type", default="", help="游戏类型过滤（pc / mobile / console 等）"),
            param("filter_tag", default="", help="筛选词（来自搜索结果中的 filter_tag）"),
        ),
    ),
    Capability(
        "suggest", "搜索框联想词", _suggest,
        params=(
            param("keyword", required=True, help="已输入的关键词"),
            param("limit", int, default=10, help="最多返回条数"),
        ),
    ),
    Capability(
        "hot_search", "搜索页热搜词 / 推荐词", _hot_search,
        params=(param("limit", int, default=10, help="最多返回条数"),),
    ),
    Capability(
        "feed", "首页推荐流（帖子）", _feed,
        params=(
            param("limit", int, default=20, help="最多返回条数"),
            param("offset", int, default=0, help="偏移，按 10 条/页翻页"),
        ),
    ),
    Capability("banner", "社区轮播：热门板块 / 已订阅板块", _banner),
    Capability("topic_categories", "社区树：近期热门 / 为你推荐 / 我的偏好板块", _topic_categories),
    Capability(
        "topic_menu", "板块详情页顶部菜单", _topic_menu,
        params=(param("topic_id", int, required=True, help="板块 id"),),
    ),
    Capability(
        "topic_feeds", "板块帖子流", _topic_feeds,
        params=(
            param("topic_id", int, required=True, help="板块 id"),
            param("limit", int, default=20, help="每页条数 1..50"),
            param("offset", int, default=0, help="偏移"),
            param("sort", default="", help="排序 key（取返回的 sort_options，如 hot-rank）"),
        ),
    ),
    Capability(
        "related", "帖子相关推荐：相似帖 + 相关板块", _related,
        params=(
            param("link_id", required=True, help="帖子 id"),
            param("limit", int, default=10, help="每类最多返回条数"),
        ),
    ),
    Capability(
        "wiki_search", "Wiki（攻略站）搜索", _wiki_search,
        params=(
            param("keyword", required=True, help="搜索关键词"),
            param("limit", int, default=20, help="每页条数 1..50"),
            param("offset", int, default=0, help="偏移"),
        ),
    ),
)
