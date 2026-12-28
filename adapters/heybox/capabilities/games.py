# -*- coding: utf-8 -*-
"""小黑盒匿名只读能力：游戏。

热门榜 / 游戏详情 / 批量基础信息 / 游戏简介 / 盒友评价。全部匿名只读（auth=False）。
"""
from __future__ import annotations

from .. import client
from ..normalize import clean, game_of, post_item, topic_of
from ._shared import PLATFORM, clamp_limit, clamp_offset, ensure_platform
from .spec import Capability, param


def _hot_games(ad, limit: int = 20, offset: int = 0) -> dict:
    """热门游戏榜。"""
    limit = clamp_limit(limit, 20)
    offset = clamp_offset(offset)
    res = client.get_result("/game/owned_game/hot_list", {"offset": offset, "limit": limit})
    raw = res.get("game_list") or []
    items = [game_of(g) for g in raw[:limit] if isinstance(g, dict)]
    return {
        "platform": PLATFORM, "count": len(items),
        "has_more": len(raw) >= limit, "offset": offset, "items": items,
    }


def _game(ad, appid: int) -> dict:
    """游戏详情（评分 / 评价统计 / 价格 / 截图 / 标签 / 所在板块）。"""
    res = client.get_result("/game/get_game_detail/", {"appid": appid})
    out = {
        "platform": PLATFORM,
        "appid": res.get("appid") or appid,
        "steam_appid": res.get("steam_appid"),
        "name": res.get("name"),
        "name_en": res.get("name_en"),
        "game_type": res.get("game_type"),
        "score": res.get("score"),
        "score_desc": res.get("score_desc"),
        "impression_score": res.get("impression_score"),
        "follow_num": res.get("follow_num"),
        "is_free": res.get("is_free"),
        "is_release": res.get("is_release"),
        "platforms": res.get("platforms") or [],
        "image": res.get("image"),
        "icon": res.get("appicon") or res.get("icon"),
        "share_url": res.get("share_url"),
        "about_the_game": clean(res.get("about_the_game")),
    }
    price = res.get("price")
    if isinstance(price, dict):
        out["price"] = {
            "current": price.get("current"), "initial": price.get("initial"),
            "discount": price.get("discount"), "is_lowest": price.get("is_lowest"),
            "lowest_price": price.get("lowest_price"), "deadline_date": price.get("deadline_date"),
        }
    shots = res.get("screenshots") or []
    out["screenshots"] = [
        {"type": s.get("type"), "url": s.get("url"), "thumbnail": s.get("thumbnail")}
        for s in shots[:10] if isinstance(s, dict)
    ]
    tags = []
    for tg in (res.get("common_tags") or []):
        if isinstance(tg, dict):
            tags.extend(clean(x) for x in (tg.get("desc_list") or []) if x)
    out["tags"] = tags
    cs = res.get("comment_stats")
    if isinstance(cs, dict):
        out["comment_stats"] = {
            k: cs.get(k) for k in (
                "score_comment", "expect_num",
                "star_1", "star_2", "star_3", "star_4", "star_5",
            )
        }
    topic = res.get("topic_detail")
    if isinstance(topic, dict):
        out["topic"] = topic_of(topic)
    return out


def _game_infos(ad, appids: str) -> dict:
    """批量取游戏基础信息；appids 用逗号分隔。"""
    res = client.get_result("/game/get_game_infos/", {"appids": appids})
    raw = res.get("base_infos") or []
    items = [game_of(g) for g in raw if isinstance(g, dict)]
    return {"platform": PLATFORM, "appids": appids, "count": len(items), "items": items}


def _game_intro(ad, steam_appid: int) -> dict:
    """游戏简介正文与配置要求（纯文本，去 HTML）。"""
    res = client.get_result(
        "/game/game_introduction/", {"steam_appid": steam_appid, "return_json": 1})
    req = res.get("pc_requirements") if isinstance(res.get("pc_requirements"), dict) else {}

    def _people(key: str) -> list[str]:
        return [clean(x.get("value")) for x in (res.get(key) or [])
                if isinstance(x, dict) and x.get("value")]

    out = {
        "platform": PLATFORM,
        "steam_appid": res.get("steam_appid") or steam_appid,
        "game_type": res.get("game_type"),
        "release_date": res.get("release_date"),
        "developers": _people("developers"),
        "publishers": _people("publishers"),
        "about_the_game": clean(res.get("about_the_game")),
        "requirements": {
            "minimum": clean(req.get("minimum")),
            "recommended": clean(req.get("recommended")),
        },
    }
    if res.get("name"):
        out["name"] = clean(res.get("name"))
    return out


def _game_posts(ad, appid: int, limit: int = 20, offset: int = 0) -> dict:
    """某款游戏的盒友评价（帖子体，带打分与游玩时长）。"""
    limit = clamp_limit(limit, 20)
    offset = clamp_offset(offset)
    res = client.get_result(
        "/bbs/app/link/game/comments", {"appid": appid, "offset": offset, "limit": limit})
    raw = res.get("links") or []
    items = [post_item(x) for x in raw[:limit] if isinstance(x, dict)]
    return {
        "platform": PLATFORM, "appid": appid,
        "total_comments": res.get("game_comment_num"),
        "total_page": res.get("total_page"),
        "count": len(items), "has_more": bool(raw) and len(raw) >= limit, "items": items,
    }


CAPABILITIES = (
    Capability(
        "hot_games", "热门游戏榜（评分 / 在线人数 / 价格 / 发售日）", _hot_games,
        params=(
            param("limit", int, default=20, help="每页条数 1..50"),
            param("offset", int, default=0, help="偏移"),
        ),
    ),
    Capability(
        "game", "游戏详情：评分 / 评价统计 / 价格 / 截图 / 标签 / 所在板块", _game,
        params=(param("appid", int, required=True, help="小黑盒游戏 appid"),),
    ),
    Capability(
        "game_infos", "批量取游戏基础信息（逗号分隔 appid）", _game_infos,
        params=(param("appids", required=True, help="逗号分隔的 appid，如 2358720,1172470"),),
    ),
    Capability(
        "game_intro", "游戏简介与配置要求（纯文本）", _game_intro,
        params=(param("steam_appid", int, required=True, help="Steam appid"),),
    ),
    Capability(
        "game_posts", "游戏的盒友评价（含打分与游玩时长）", _game_posts,
        params=(
            param("appid", int, required=True, help="小黑盒游戏 appid"),
            param("limit", int, default=20, help="每页条数 1..50"),
            param("offset", int, default=0, help="偏移"),
        ),
    ),
)
