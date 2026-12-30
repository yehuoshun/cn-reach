from __future__ import annotations
import re
import time
from html import unescape
from urllib.parse import quote
from ... import client
from ..spec import Capability, param
from .common import LIVE_API, PGC_PATH, BJ_OFFSET, TAG_RE, BLOCK_RE, SPACE_RE, BLANK_RE, _DM_PARAMS, _RISK_CODES, _LIVE_STATUS, _DYN_KIND, _bj_time, _time, _clip, _short, _fix_url, _clean, _dur, _num, _video_item
from .ranking import _ranking, _popular
from .space import _space_wbi_get, _up_info, _space_video, _up_videos
from .pgc import _season, _TIMELINE_TYPES, _bangumi_timeline, _bangumi_rank
from .dynamic import _dyn_item, _dynamic
from .articles import _user_articles, _user_fav_folders, _article_rank
from .live import _live_rooms, _popular_series, _home_feed


CAPABILITIES: list[Capability] = [
    Capability(
        name="ranking",
        summary="排行榜：按分区看全站/分区热榜（rid=0 为全站）",
        handler=_ranking,
        params=(
            param("rid", int, default=0, help="分区号，0=全站"),
            param("limit", int, default=50, help="最多返回条数"),
        ),
        auth=False,
    ),
    Capability(
        name="popular",
        summary="综合热门：全站当前热门视频列表",
        handler=_popular,
        params=(
            param("page", int, default=1, help="页码"),
            param("page_size", int, default=20, help="每页条数"),
        ),
        auth=False,
    ),
    Capability(
        name="up_info",
        summary="UP主信息：昵称 / 签名 / 等级 / 头像 / 主页链接",
        handler=_up_info,
        params=(param("mid", int, required=True, help="UP主 mid"),),
        auth=False,
    ),
    Capability(
        name="up_videos",
        summary="UP主投稿：按发布时间倒序列出该UP主的视频",
        handler=_up_videos,
        params=(
            param("mid", int, required=True, help="UP主 mid"),
            param("page", int, default=1, help="页码"),
            param("page_size", int, default=20, help="每页条数"),
        ),
        auth=False,
    ),
    Capability(
        name="season",
        summary="番剧/影视季：简介、评分、播放数与分集列表",
        handler=_season,
        params=(
            param("season_id", int, help="番剧 ss 号（与 ep_id 二选一）"),
            param("ep_id", int, help="单集 ep 号（与 season_id 二选一）"),
        ),
        auth=False,
    ),
    Capability(
        name="dynamic",
        summary="UP主动态：最新动态（视频/图文/专栏/转发）与互动数",
        handler=_dynamic,
        params=(
            param("mid", int, required=True, help="UP主 mid"),
            param("offset", str, default="", help="翻页游标，空串=第一页"),
            param("limit", int, default=20, help="最多返回条数"),
        ),
        auth=False,
    ),
    Capability(
        name="bangumi_timeline",
        summary="番剧时间表：按日期列出每天更新与开播的番剧",
        handler=_bangumi_timeline,
        params=(
            param("types", int, default=1, help="1=番剧 2=国创 3=电影 4=电视剧 5=纪录片 6=动画"),
            param("before", int, default=3, help="往前看几天（0~10）"),
            param("after", int, default=3, help="往后看几天（0~10）"),
        ),
        auth=False,
    ),
    Capability(
        name="bangumi_rank",
        summary="番剧排行榜：按榜单周期与类型看排名、评分与新集",
        handler=_bangumi_rank,
        params=(
            param("day", int, default=3, help="榜单周期：1=日榜 3=三日榜 7=周榜"),
            param("season_type", int, default=1, help="1=番剧 2=国创 3=电影 4=电视剧 5=纪录片"),
            param("limit", int, default=50, help="最多返回条数（上限 100）"),
        ),
        auth=False,
    ),
    Capability(
        name="user_articles",
        summary="UP主专栏 / 笔记列表（标题 / 摘要 / 作者 / 链接）",
        handler=_user_articles,
        params=(
            param("mid", int, required=True, help="UP主 mid"),
            param("page", int, default=1, help="页码，从 1 开始"),
            param("page_size", int, default=20, help="每页条数（上限 50）"),
        ),
        auth=False,
    ),
    Capability(
        name="user_fav_folders",
        summary="UP主公开收藏夹列表（夹名 / 条目数 / 创建时间）",
        handler=_user_fav_folders,
        params=(
            param("up_mid", int, required=True, help="UP主 mid"),
            param("page", int, default=1, help="页码，从 1 开始"),
            param("page_size", int, default=20, help="每页条数（上限 50）"),
        ),
        auth=False,
    ),
    Capability(
        name="live_rooms",
        summary="直播首页房间列表（分区推荐、人气、区名）",
        handler=_live_rooms,
        params=(param("limit", int, default=20, help="最多返回条数（上限 50）"),),
        auth=False,
    ),
    Capability(
        name="article_rank",
        summary="专栏排行榜：按排名列出热门专栏（标题 / 作者 / 数据）",
        handler=_article_rank,
        params=(param("limit", int, default=20, help="最多返回条数（上限 200）"),),
        auth=False,
    ),
    Capability(
        name="popular_series",
        summary="每周热门系列：按周列出往期期号与主题",
        handler=_popular_series,
        params=(param("limit", int, default=20, help="最多返回条数（上限 100）"),),
        auth=False,
    ),
    Capability(
        name="home_feed",
        summary="首页推荐：当前首页推荐流的视频（每次结果不同）",
        handler=_home_feed,
        params=(param("limit", int, default=10, help="最多返回条数（上限 30）"),),
        auth=False,
    ),
]
