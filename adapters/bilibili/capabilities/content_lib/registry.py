from __future__ import annotations
import json
import urllib.error
import urllib.parse
import urllib.request
from ... import client
from ...adapter import _bj_time, _clean, _ts
from ..spec import Capability, param
import json
import urllib.parse
import urllib.request
from .common import PLATFORM, _to_int, _ensure_platform, _view, _search, _video, _subtitle, _comments, _pages
from .comments import _reply_item, _replies
from .discovery import _related, _hot_search, _suggest, _tags
from .collections import _collection_entry, _collections, _collection_item, _collection_items
from .notes import _cvid_num, _quill_text, _aid_of, _note_item, _notes, _note, _note_forbid


# ───────────────────────── 能力注册表 ─────────────────────────

CAPABILITIES: list[Capability] = [
    Capability(
        name="search",
        summary="按关键词搜索，支持视频 / 用户 / 直播 / 专栏 / 番剧 / 影视，可排序翻页",
        handler=_search,
        params=(
            param("keyword", str, required=True, help="关键词"),
            param("search_type", str, default="video",
                  help="类型：video(视频) / user(用户) / live(直播综合) / live_room(直播间) / live_user(主播) / article(专栏) / bangumi(番剧) / movie(影视)"),
            param("page", int, default=1, help="页码，从 1 开始"),
            param("page_size", int, default=20, help="每页条数"),
            param("order", str, default="totalrank",
                  help="排序：totalrank(综合) / click(播放) / pubdate(最新) / dm(弹幕)，仅视频生效"),
            param("limit", int, default=20, help="最多返回条数"),
        ),
    ),
    Capability(
        name="video",
        summary="视频详情（标题/UP主/时长/统计/分P）",
        handler=_video,
        params=(param("target", str, required=True, help="BV 号或视频 URL"),),
    ),
    Capability(
        name="subtitle",
        summary="取字幕；没有字幕时兜底返回简介和热评",
        handler=_subtitle,
        params=(
            param("target", str, required=True, help="BV 号或视频 URL"),
            param("cid", int, default=None, help="分P 的 cid，默认第一P"),
            param("max_chars", int, default=None, help="正文最多返回多少字符"),
        ),
    ),
    Capability(
        name="comments",
        summary="取评论（热评或最新）",
        handler=_comments,
        params=(
            param("target", str, required=True, help="BV 号或视频 URL"),
            param("limit", int, default=20, help="最多返回条数"),
            param("sort", str, default="hot", help="排序：hot(热度) / time(时间)"),
        ),
    ),
    Capability(
        name="pages",
        summary="分P 列表（cid / 标题 / 时长）",
        handler=_pages,
        params=(param("target", str, required=True, help="BV 号或视频 URL"),),
    ),
    Capability(
        name="replies",
        summary="楼中楼子评论（不给 root 时自动挑一条有回复的热评）",
        handler=_replies,
        params=(
            param("target", str, required=True, help="BV 号或视频 URL"),
            param("root", int, default=None, help="主评论 rpid"),
            param("limit", int, default=20, help="最多返回条数"),
        ),
    ),
    Capability(
        name="related",
        summary="相关推荐视频",
        handler=_related,
        params=(
            param("target", str, required=True, help="BV 号或视频 URL"),
            param("limit", int, default=20, help="最多返回条数"),
        ),
    ),
    Capability(
        name="hot_search",
        summary="B站热搜榜（关键词 / 热度 / 跳转信息，匿名可用）",
        handler=_hot_search,
        params=(param("limit", int, default=10, help="最多返回条数"),),
    ),
    Capability(
        name="suggest",
        summary="搜索联想词（关键词补全候选，匿名可用）",
        handler=_suggest,
        params=(
            param("keyword", str, required=True, help="关键词"),
            param("limit", int, default=10, help="最多返回条数"),
        ),
    ),
    Capability(
        name="tags",
        summary="视频标签列表（标签名 / 分类 / 使用与关注计数）",
        handler=_tags,
        params=(param("target", str, required=True, help="BV 号或视频 URL"),),
    ),
    Capability(
        name="collections",
        summary="UP主的合集 / 系列列表",
        handler=_collections,
        params=(
            param("mid", int, required=True, help="UP主 mid"),
            param("page", int, default=1, help="页码，从 1 开始"),
            param("page_size", int, default=20, help="每页条数（上限 50）"),
            param("limit", int, default=20, help="最多返回条数"),
        ),
    ),
    Capability(
        name="collection_items",
        summary="合集 / 系列内的视频列表",
        handler=_collection_items,
        params=(
            param("mid", int, required=True, help="UP主 mid"),
            param("collection_id", int, required=True, help="合集 id 或系列 id"),
            param("kind", str, default="season", help="类型：season(合集) / series(系列)"),
            param("page", int, default=1, help="页码，从 1 开始"),
            param("page_size", int, default=20, help="每页条数（上限 50）"),
        ),
    ),
    Capability(
        name="notes",
        summary="稿件的公开笔记列表（标题 / 作者 / 点赞 / 链接，匿名可用）",
        handler=_notes,
        params=(
            param("target", str, required=True, help="BV 号或视频 URL"),
            param("page", int, default=1, help="页码，从 1 开始"),
            param("page_size", int, default=20, help="每页条数（上限 50）"),
        ),
    ),
    Capability(
        name="note",
        summary="单篇公开笔记内容（标题 / 作者 / 正文纯文本 / 标签）",
        handler=_note,
        params=(param("cvid", str, required=True, help="公开笔记 cvid（数字或 cv 号）"),),
    ),
    Capability(
        name="note_forbid",
        summary="稿件是否禁止添加笔记",
        handler=_note_forbid,
        params=(param("target", str, required=True, help="BV 号或视频 URL"),),
    ),
]
