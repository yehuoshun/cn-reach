"""B站适配器：搜索 / 视频详情 / 字幕 / 评论。

只读。不提供任何写操作（收藏、关注、发评论）。
"""
from __future__ import annotations

import re
import time
import urllib.parse

from . import client
from .adapter_lib.common import BJ_OFFSET, TAG_RE, _bj_time, _clean, _ts
from .adapter_lib.core import CoreMixin
from .adapter_lib.media import MediaMixin
from .adapter_lib.search import SearchMixin
from .client import API, BiliError, parse_bvid, wbi_mix, wbi_query


def get_json(url, cookie: str = "", *args, **kwargs):
    """门面转发：实现分片调用本函数，兼容 A.get_json / C.get_json 两种 mock 口径。"""
    return client.get_json(url, cookie, *args, **kwargs)


class BilibiliAdapter(SearchMixin, MediaMixin, CoreMixin):
    """门面：按职责组合 core / search / media 三个实现分片。"""
