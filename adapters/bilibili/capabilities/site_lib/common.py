# -*- coding: utf-8 -*-
"""L1 站点结构能力：排行榜 / 热门 / 分区 / UP主信息与投稿 / 番剧影视 / 专栏 / 直播 / 公开收藏夹 / 关注数 / 动态 / 时间表 / 用户列表 / 直播取流。

全部只读；auth 一律 False —— cookie 传了就用（少踩风控），不传也尽量能出数据。
输出统一成「一眼能看懂」的形状：标题 / 作者 / 链接 / 计数 / 时间（北京时间）。
"""
from __future__ import annotations

import re
import time
from html import unescape
from urllib.parse import quote

from ... import client
from ..spec import Capability, param

# 直播不在 api.bilibili.com 域上；番剧在 api.bilibili.com 但路径在 /pgc 下
LIVE_API = "https://api.live.bilibili.com"
PGC_PATH = "/pgc/view/web/season"

# 统一按北京时间（UTC+8）渲染，不依赖本机时区 —— 与 adapter.py 的 _bj_time 同款写法。
BJ_OFFSET = 8 * 3600

TAG_RE = re.compile(r"<[^>]+>")
BLOCK_RE = re.compile(r"(?i)<\s*(?:br|/p|/div|/h[1-6]|/li)\s*/?\s*>")
SPACE_RE = re.compile(r"[ \t\u3000]+")
BLANK_RE = re.compile(r"\n{3,}")

# 空间类接口的风控指纹参数：B站网页端每次请求都会带，缺了容易被 -352。
# 实测（匿名，2026-11）：acc/info 不带 → code=-352 风控校验失败；加上 → code=0。
_DM_PARAMS = {
    "dm_img_list": "[]",
    "dm_img_str": "V2ViR0wgMS4wIChPcGVuR0wgRVMgMi4wIENocm9taXVtKQ",
    "dm_cover_img_str": (
        "QU5HTEUgKE5WSURJQSwgTlZJRElBIEdlRm9yY2UgR1RYIDE2NTAgKE5WSURJQSBHZUZvcmNlIEdUWCAxNjUwKSk"
    ),
    "dm_img_inter": '{"ds":[],"wh":[0,0,0],"of":[0,0,0]}',
}

# 命中这些码就补指纹再试一次：-352/-412 风控、-799 频控、HTTP 412
_RISK_CODES = {-352, -412, -799, 412}

_LIVE_STATUS = {0: "未开播", 1: "直播中", 2: "轮播中"}

# 动态类型 → 中文短标签（不懂的类型原样回显）
_DYN_KIND = {
    "DYNAMIC_TYPE_AV": "视频",
    "DYNAMIC_TYPE_DRAW": "图文",
    "DYNAMIC_TYPE_WORD": "动态",
    "DYNAMIC_TYPE_ARTICLE": "专栏",
    "DYNAMIC_TYPE_FORWARD": "转发",
    "DYNAMIC_TYPE_LIVE_RCMD": "直播",
    "DYNAMIC_TYPE_PGC": "番剧",
    "DYNAMIC_TYPE_OPUS": "图文",
    "DYNAMIC_TYPE_COMMON_SQUARE": "分享",
    "DYNAMIC_TYPE_MUSIC": "音乐",
    "DYNAMIC_TYPE_COURSES": "课程",
    "DYNAMIC_TYPE_NONE": "动态",
}


# ───────────────────────── 渲染小工具 ─────────────────────────

def _bj_time(ts, fmt: str = "%Y-%m-%d %H:%M") -> str:
    """epoch 秒 → 北京时间字符串（用 gmtime+偏移，不调 localtime，跨平台确定）。"""
    return time.strftime(fmt, time.gmtime(int(ts or 0) + BJ_OFFSET))


def _time(ts, fmt: str = "%Y-%m-%d %H:%M"):
    """带空值保护：没有时间戳就返回 None，别渲染成 1970。"""
    if ts in (None, "", 0, "0"):
        return None
    try:
        return _bj_time(ts, fmt)
    except (TypeError, ValueError):
        return None


def _clip(text):
    """已经是「2024-06-22 20:00:00」这种北京时间字符串时，只留到分钟。

    B站没开播/没数据时会给「0000-00-00 00:00:00」这种占位串，统一当没有。
    """
    s = str(text or "").strip()
    if not s or s.startswith("0000"):
        return None
    return s[:16]


def _short(text, n) -> str | None:
    """超长截断并加省略号（动态正文/标题只给人看个大概）。"""
    s = str(text or "").strip()
    if not s:
        return None
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def _fix_url(url):
    """动态里常给 「//www.bilibili.com/...」这种协议相对链接，补成 https。"""
    s = str(url or "").strip()
    if s.startswith("//"):
        return "https:" + s
    if s.startswith("http://"):
        return "https://" + s[len("http://"):]
    return s or None


def _clean(text) -> str:
    """去掉 HTML 标签（标题 / 简介里常带 <em> 之类）。"""
    return unescape(TAG_RE.sub("", str(text or ""))).strip()


def _dur(sec) -> str:
    """秒 → mm:ss（超过 1 小时给 h:mm:ss）。"""
    try:
        s = int(float(sec or 0))
    except (TypeError, ValueError):
        return ""
    h, m, rest = s // 3600, s % 3600 // 60, s % 60
    return f"{h}:{m:02d}:{rest:02d}" if h else f"{m:02d}:{rest:02d}"


def _num(v):
    """计数统一 int；拿不到就 None（别把字符串当数字算）。"""
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _video_item(v: dict) -> dict:
    """ranking / popular / newlist 三条接口的视频对象形状基本一致，统一成一样。"""
    st = v.get("stat") or {}
    owner = v.get("owner") or {}
    bv = v.get("bvid") or ""
    return {
        "id": bv,
        "aid": v.get("aid"),
        "title": _clean(v.get("title")),
        "author": owner.get("name"),
        "mid": owner.get("mid"),
        "url": f"https://www.bilibili.com/video/{bv}" if bv else v.get("short_link_v2"),
        "partition": v.get("tname"),
        "duration": _num(v.get("duration")),
        "duration_hms": _dur(v.get("duration")),
        "pubdate": _time(v.get("pubdate")),
        "stats": {
            "view": _num(st.get("view")),
            "danmaku": _num(st.get("danmaku")),
            "reply": _num(st.get("reply")),
            "favorite": _num(st.get("favorite")),
            "coin": _num(st.get("coin")),
            "share": _num(st.get("share")),
            "like": _num(st.get("like")),
        },
        "cover": v.get("pic"),
    }
