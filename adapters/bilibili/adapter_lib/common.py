"""B站适配器：搜索 / 视频详情 / 字幕 / 评论。

只读。不提供任何写操作（收藏、关注、发评论）。
"""
from __future__ import annotations

import re
import time
import urllib.parse

from .. import client
from ..client import API, BiliError, get_json, parse_bvid, wbi_mix, wbi_query

TAG_RE = re.compile(r"<[^>]+>")

# 统一按北京时间（UTC+8）渲染，不依赖本机时区 —— Linux / macOS / Windows 结果一致。
BJ_OFFSET = 8 * 3600


def _clean(text: str | None) -> str:
    return TAG_RE.sub("", text or "").strip()


def _ts(sec: float | int | None) -> str:
    s = int(sec or 0)
    return f"{s // 60:02d}:{s % 60:02d}"


def _bj_time(ts: float | int | None, fmt: str = "%Y-%m-%d %H:%M") -> str:
    """epoch 秒 → 北京时间字符串（用 gmtime+偏移，不调 localtime，跨平台确定）。"""
    return time.strftime(fmt, time.gmtime(int(ts or 0) + BJ_OFFSET))



def get_json(url, cookie: str = "", *args, **kwargs):
    """经门面转发，使 A.get_json 与 C.get_json 两种 patch 口径都生效。"""
    from .. import adapter as _facade
    return _facade.get_json(url, cookie, *args, **kwargs)
