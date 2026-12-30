# -*- coding: utf-8 -*-
"""L1 内容取数能力门面：保留原公开名，实现按职责拆到 content_lib/。"""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request

from .. import client
from ..adapter import _bj_time, _clean, _ts
from .content_lib.collections import (
    _collection_entry, _collection_item, _collection_items, _collections,
)
from .content_lib.comments import _reply_item, _replies
from .content_lib.common import (
    PLATFORM, _comments, _ensure_platform, _pages, _search, _subtitle, _to_int, _video, _view,
)
from .content_lib.discovery import _hot_search, _related, _suggest, _tags
from .content_lib.notes import (
    _aid_of, _note, _note_forbid, _note_item, _notes, _cvid_num, _quill_text,
)
from .content_lib.registry import CAPABILITIES
from .spec import Capability, param
