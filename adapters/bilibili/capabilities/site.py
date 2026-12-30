# -*- coding: utf-8 -*-
"""L1 站点结构能力门面：保留原公开名，实现按职责拆到 site_lib/。"""
from __future__ import annotations

import re
import time
from html import unescape
from urllib.parse import quote

from .. import client
from .site_lib.articles import _article_rank, _user_articles, _user_fav_folders
from .site_lib.common import (
    BJ_OFFSET, BLOCK_RE, BLANK_RE, LIVE_API, PGC_PATH, SPACE_RE, TAG_RE,
    _DYN_KIND, _DM_PARAMS, _LIVE_STATUS, _RISK_CODES, _bj_time, _clean, _clip, _dur,
    _fix_url, _num, _short, _time, _video_item,
)
from .site_lib.dynamic import _dyn_item, _dynamic
from .site_lib.live import _home_feed, _live_rooms, _popular_series
from .site_lib.pgc import (
    _TIMELINE_TYPES, _bangumi_rank, _bangumi_timeline, _season,
)
from .site_lib.ranking import _popular, _ranking
from .site_lib.registry import CAPABILITIES
from .site_lib.space import _space_video, _space_wbi_get, _up_info, _up_videos
from .spec import Capability, param
