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
from urllib.parse import quote


# ───────────────────────── UP主 ─────────────────────────

def _space_wbi_get(path: str, params: dict, cookie: str) -> dict:
    """空间接口统一入口：先按最小参数打，被风控就补 dm_* 指纹再打一次。

    B站 space 系列对匿名请求很挑：不带 dm_* 指纹常常 -352 / HTTP 412。
    """
    url = f"{client.API}{path}"
    try:
        return client.wbi_get(url, params, cookie)
    except client.BiliError as e:
        # -101（账号未登录）也值得补指纹再试一次：部分 space 接口只认指纹不认登录态
        retryable = (e.code in _RISK_CODES or e.kind == "risk"
                     or (e.kind == "auth" and e.code in (-101, -400)))
        if not retryable:
            raise
    return client.wbi_get(url, {**params, **_DM_PARAMS}, cookie)


def _up_info(ad, mid) -> dict:
    """UP主名片（wbi 签名；data 就是 UP 主对象）。"""
    mid = int(mid)
    cookie = client.ensure_buvid(ad.cookie or "")
    d = _space_wbi_get("/x/space/wbi/acc/info", {"mid": mid}, cookie).get("data") or {}
    if not d:
        raise client.BiliError(f"UP主不存在或不可见：mid={mid}", kind="not_found")
    return {
        "platform": ad.name,
        "mid": _num(d.get("mid")) or mid,
        "name": d.get("name"),
        "sex": d.get("sex"),
        "sign": d.get("sign"),
        "level": _num(d.get("level")),
        "rank": _num(d.get("rank")),
        "face": d.get("face"),
        "jointime": _time(d.get("jointime"), "%Y-%m-%d"),
        "url": f"https://space.bilibili.com/{mid}",
    }


def _space_video(v: dict) -> dict:
    """space/wbi/arc/search 的 data.list.vlist 单项。"""
    bv = v.get("bvid") or ""
    return {
        "id": bv,
        "aid": v.get("aid"),
        "title": _clean(v.get("title")),
        "author": v.get("author"),
        "url": f"https://www.bilibili.com/video/{bv}" if bv else None,
        "duration": v.get("length"),
        "play": _num(v.get("play")),
        "danmaku": _num(v.get("video_review")),
        "comment": _num(v.get("comment")),
        "pubdate": _time(v.get("created")),
        "desc": _clean(v.get("description"))[:120],
        "cover": v.get("pic"),
    }


def _up_videos(ad, mid, page=1, page_size=20) -> dict:
    """UP主投稿列表（wbi 签名）。

    注意：data.list 是个对象 {slist, tlist, vlist}，真正的投稿在 data.list.vlist，
    总数在 data.page.count —— 别对 data.list 直接 len()。
    """
    mid, page, page_size = int(mid), int(page or 1), int(page_size or 20)
    cookie = client.ensure_buvid(ad.cookie or "")
    data = _space_wbi_get(
        "/x/space/wbi/arc/search",
        {"mid": mid, "pn": page, "ps": page_size, "order": "pubdate"},
        cookie,
    ).get("data") or {}
    if not data:
        raise client.BiliError(f"取不到投稿列表：mid={mid}", kind="not_found")
    lst = data.get("list")
    if isinstance(lst, dict):
        raw = lst.get("vlist") or []
    elif isinstance(lst, list):  # 老版本直接给数组，留着兼容
        raw = lst
    else:
        raw = []
    items = [_space_video(v) for v in raw if isinstance(v, dict)]
    author = raw[0].get("author") if raw and isinstance(raw[0], dict) else None
    return {
        "platform": ad.name,
        "mid": mid,
        "page": page,
        "page_size": page_size,
        "total": _num((data.get("page") or {}).get("count")),
        "count": len(items),
        "author": author,
        "url": f"https://space.bilibili.com/{mid}/video",
        "items": items,
    }
