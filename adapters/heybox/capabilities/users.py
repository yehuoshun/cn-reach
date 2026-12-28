# -*- coding: utf-8 -*-
"""小黑盒匿名只读能力：用户。

用户主页资料 / 用户投稿列表。全部匿名只读（auth=False）。
"""
from __future__ import annotations

from .. import client
from ..normalize import clean, post_item, user_of
from ._shared import PLATFORM, clamp_limit, clamp_offset, ensure_platform
from .spec import Capability, param


def _user(ad, userid: str) -> dict:
    """用户主页资料：等级 / 签名 / IP 属地 / 关注与粉丝统计。"""
    res = client.get_result("/bbs/app/profile/user/profile", {"userid": userid})
    detail = res.get("account_detail") if isinstance(res.get("account_detail"), dict) else res
    info = user_of(detail, fallback_id=userid)
    bbs = detail.get("bbs_info") if isinstance(detail.get("bbs_info"), dict) else {}
    return {
        "platform": PLATFORM,
        "userid": info["userid"],
        "name": info["name"],
        "avatar": info["avatar"],
        "level": info["level"],
        "signature": clean(detail.get("signature")),
        "ip_location": detail.get("ip_location"),
        "stats": {
            "follow": bbs.get("follow_num"), "fans": bbs.get("fan_num"),
            "posts": bbs.get("post_link_num"), "liked": bbs.get("be_favoured_num"),
            "likes_given": bbs.get("awd_num"),
        },
    }


def _user_posts(ad, userid: str, limit: int = 20, offset: int = 0) -> dict:
    """用户发布的帖子列表。"""
    limit = clamp_limit(limit, 20)
    offset = clamp_offset(offset)
    res = client.get_result(
        "/bbs/app/profile/user/link/list_v2",
        {"userid": userid, "offset": offset, "limit": limit})
    raw = res.get("post_links") or []
    items = [post_item(x) for x in raw[:limit] if isinstance(x, dict)]
    return {
        "platform": PLATFORM, "userid": userid,
        "user": user_of(res.get("user"), fallback_id=userid),
        "total_page": res.get("total_page"), "count": len(items),
        "has_more": bool(raw) and len(raw) >= limit, "items": items,
    }


CAPABILITIES = (
    Capability(
        "user", "用户主页资料：等级 / 签名 / IP 属地 / 关注与粉丝统计", _user,
        params=(param("userid", required=True, help="用户 userid"),),
    ),
    Capability(
        "user_posts", "用户发布的帖子列表", _user_posts,
        params=(
            param("userid", required=True, help="用户 userid"),
            param("limit", int, default=20, help="每页条数 1..50"),
            param("offset", int, default=0, help="偏移"),
        ),
    ),
)
