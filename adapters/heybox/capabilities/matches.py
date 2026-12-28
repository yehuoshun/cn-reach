# -*- coding: utf-8 -*-
"""小黑盒匿名只读能力：赛事（游戏列表 / 联赛 / 赛程）。

实测：/oa/match/match/list/data 不带 league_id 时返回空列表，带 league_id 才有赛程；
所以 match_list 虽把 league_id 声明为可选（与参考实现同参），文档建议先查联赛再传。
"""
from __future__ import annotations

from .. import client
from ..normalize import bj_time, clean
from ._shared import PLATFORM, clamp_limit, clamp_offset, ensure_platform
from .spec import Capability, param


def _match_games(ad) -> dict:
    """赛事中心：支持赛事模块的游戏列表。"""
    res = client.get_result("/oa/match/game/list/data")
    items = []
    for g in (res.get("games") or []):
        if isinstance(g, dict):
            img = (g.get("img") or "").strip()
            items.append({
                "appid": g.get("appid"), "name": g.get("name"),
                "image": img or None,
                "league_types": g.get("league_type_list") or [],
                "hidden": bool(g.get("is_hidden")),
            })
    return {"platform": PLATFORM, "count": len(items), "items": items}


def _match_leagues(ad, appid: int) -> dict:
    """某游戏的联赛列表。"""
    res = client.get_result("/oa/match/league/list/data", {"appid": appid})
    raw = res.get("leagues") or []
    items = []
    for l in raw:
        if isinstance(l, dict):
            items.append({
                "league_id": l.get("league_id"), "appid": l.get("appid") or appid,
                "name": l.get("name"), "desc": clean(l.get("desc")),
                "icon": l.get("icon"), "team_num": l.get("team_num"),
                "start_time": bj_time(l.get("start_time")),
                "start_timestamp": l.get("start_time"),
                "end_time": bj_time(l.get("end_time")),
                "end_timestamp": l.get("end_time"),
                "closest_match_time": bj_time(l.get("closest_match_time")),
            })
    total = res.get("total")
    return {
        "platform": PLATFORM, "appid": appid,
        "total": total if total is not None else len(items),
        "count": len(items), "items": items,
    }


def _match_list(ad, appid: int, league_id: str = "", limit: int = 20,
                offset: int = 0) -> dict:
    """赛程列表；league_id 取自 match_leagues 返回的 league_id。"""
    limit = clamp_limit(limit, 20)
    offset = clamp_offset(offset)
    params = {"appid": appid, "offset": offset, "limit": limit}
    if league_id:
        params["league_id"] = league_id
    res = client.get_result("/oa/match/match/list/data", params)
    raw = res.get("match_list") or []
    items = []
    for m in raw[:limit]:
        if isinstance(m, dict):
            items.append({
                "id": m.get("id"),
                "hash_tag_id": m.get("hash_tag_id"), "hash_tag_name": m.get("hash_tag_name"),
                "team1": {"id": m.get("team1_id"), "name": m.get("team1_name"),
                          "score": m.get("team1_score")},
                "team2": {"id": m.get("team2_id"), "name": m.get("team2_name"),
                          "score": m.get("team2_score")},
                "start_time": bj_time(m.get("start_time")),
                "start_timestamp": m.get("start_time"),
                "state": m.get("state"), "bo": m.get("bo"), "link_id": m.get("link_id"),
            })
    return {
        "platform": PLATFORM, "appid": appid, "league_id": league_id or None,
        "count": len(items), "has_more": bool(raw) and len(raw) >= limit, "items": items,
    }


CAPABILITIES = (
    Capability("match_games", "赛事中心：支持赛事模块的游戏列表", _match_games),
    Capability(
        "match_leagues", "某游戏的联赛列表（含起止时间与参赛队数）", _match_leagues,
        params=(param("appid", int, required=True, help="赛事游戏 appid（取 match_games）"),),
    ),
    Capability(
        "match_list", "赛程列表（建议传 match_leagues 返回的 league_id）", _match_list,
        params=(
            param("appid", int, required=True, help="赛事游戏 appid"),
            param("league_id", default="", help="联赛 id（不传时接口可能返回空列表）"),
            param("limit", int, default=20, help="每页条数 1..50"),
            param("offset", int, default=0, help="偏移"),
        ),
    ),
)
