# -*- coding: utf-8 -*-
"""小黑盒匿名只读能力门面：保留原公开名，实现按职责拆到 content_lib/。"""
from __future__ import annotations

from .. import client
from ..normalize import clean, game_of, post_item, topic_of, user_of
from ._shared import PLATFORM, clamp_limit, clamp_offset, image_url
from .content_lib.community import (
    _banner, _feed, _related, _topic_categories, _topic_feeds, _topic_menu, _wiki_search,
)
from .content_lib.registry import CAPABILITIES
from .content_lib.search import (
    SEARCH_SORTS, SEARCH_TYPES, TIME_RANGES,
    _hot_search, _search, _search_item, _suggest,
)
from .spec import Capability, param
