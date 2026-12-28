# -*- coding: utf-8 -*-
"""响应归一化：把小黑盒原始字段收敛成稳定的只读结构（统一北京时间、统一 items/count）。"""
from __future__ import annotations

import html
import re
import time

TAG_RE = re.compile(r"<[^>]+>")
BJ_OFFSET = 8 * 3600  # 北京时间（UTC+8），不依赖本机时区


def clean(text) -> str:
    """去 HTML 标签并反转义实体。"""
    if text is None:
        return ""
    return html.unescape(TAG_RE.sub("", str(text))).strip()


def bj_time(ts, fmt: str = "%Y-%m-%d %H:%M") -> str | None:
    """epoch 秒（也接受数字字符串）→ 北京时间字符串；无效返回 None。"""
    if ts in (None, ""):
        return None
    try:
        sec = int(float(ts))
    except (TypeError, ValueError):
        return None
    if sec <= 0:
        return None
    return time.strftime(fmt, time.gmtime(sec + BJ_OFFSET))


def post_url(linkid) -> str | None:
    """小黑盒网页端帖子链接。"""
    if linkid in (None, ""):
        return None
    return f"https://www.xiaoheihe.cn/app/bbs/link/{linkid}"


def user_of(u, fallback_id=None, fallback_name: str = "") -> dict:
    """把 user / account_detail / 搜索用户信息统一成一个用户摘要。"""
    u = u if isinstance(u, dict) else {}
    level_info = u.get("level_info")
    level = level_info.get("level") if isinstance(level_info, dict) else level_info
    return {
        "userid": u.get("userid") or u.get("user_id") or fallback_id,
        "name": u.get("username") or u.get("name") or fallback_name,
        "avatar": u.get("avatar") or u.get("avartar") or u.get("user_pic"),
        "level": level,
    }


def post_item(link: dict) -> dict:
    """把帖子（feed / 搜索 / 社区 / 评价 / 用户投稿通用）归一成统一条目。"""
    link = link if isinstance(link, dict) else {}
    linkid = link.get("linkid") or link.get("link_id") or link.get("id")
    user = link.get("user") or {}
    topics = []
    for t in (link.get("topics") or []):
        if isinstance(t, dict) and t.get("name"):
            topics.append({"topic_id": t.get("topic_id"), "name": t.get("name")})
    hashtags = []
    for h in (link.get("hashtags") or []):
        if isinstance(h, dict) and h.get("name"):
            hashtags.append(h.get("name"))
    out = {
        "id": linkid,
        "title": clean(link.get("title")),
        "text": clean(link.get("description") or link.get("text") or "")[:300],
        "author": user_of(
            user,
            fallback_id=link.get("userid"),
            fallback_name=str(link.get("username") or ""),
        ),
        "topics": topics,
        "hashtags": hashtags,
        "create_at": bj_time(link.get("create_at")),
        "images": list(link.get("imgs") or [])[:9],
        "has_video": bool(link.get("has_video")),
        "stats": {
            "likes": link.get("link_award_num"),
            "comments": link.get("comment_num"),
            "forwards": link.get("forward_num"),
        },
        "url": post_url(linkid),
    }
    if link.get("score") is not None:
        out["score"] = link.get("score")
    if link.get("play_state"):
        out["play_state"] = link.get("play_state")
    return out


def game_of(g: dict) -> dict:
    """把游戏列表 / 搜索 / 基础信息条目归一成统一条目。"""
    g = g if isinstance(g, dict) else {}
    out = {
        "appid": g.get("appid") if g.get("appid") is not None else g.get("steam_appid"),
        "steam_appid": g.get("steam_appid"),
        "name": g.get("name"),
        "score": g.get("score"),
        "follow_num": g.get("follow_num"),
        "platforms": g.get("platforms") or [],
        "game_type": g.get("game_type"),
        "image": g.get("image") or g.get("appicon") or g.get("icon"),
        "icon": g.get("appicon") or g.get("icon"),
        "is_free": g.get("is_free"),
        "release_date": g.get("release_date"),
        "release_timestamp": g.get("release_timestamp"),
    }
    for k in ("online_player", "chinese_support", "week_peak_change", "follow_state"):
        if g.get(k) is not None:
            out[k] = g.get(k)
    price = g.get("price")
    if isinstance(price, dict):
        out["price"] = {
            "current": price.get("current"),
            "initial": price.get("initial"),
            "discount": price.get("discount"),
            "is_lowest": price.get("is_lowest"),
        }
    elif price is not None:
        out["price"] = price
    return out


def topic_of(t: dict) -> dict:
    """把社区 / 话题条目归一。"""
    t = t if isinstance(t, dict) else {}
    game = t.get("game")
    if isinstance(game, dict):
        game = {
            "appid": game.get("appid") if game.get("appid") is not None else game.get("app_id"),
            "name": game.get("name"),
            "game_type": game.get("game_type"),
        }
    else:
        game = None
    out = {
        "topic_id": t.get("topic_id"),
        "name": t.get("name"),
        "hot": t.get("hot"),
        "icon": t.get("pic_url") or t.get("small_pic_url"),
        "background": t.get("bg_pic_url"),
        "game": game,
    }
    return out
