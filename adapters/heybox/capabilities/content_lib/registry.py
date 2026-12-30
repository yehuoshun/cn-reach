from __future__ import annotations
from ... import client
from ...normalize import clean, game_of, post_item, topic_of, user_of
from .._shared import PLATFORM, clamp_limit, clamp_offset, image_url
from ..spec import Capability, param
from .search import SEARCH_TYPES, SEARCH_SORTS, TIME_RANGES, _search_item, _search, _suggest, _hot_search
from .community import _feed, _banner, _topic_categories, _topic_menu, _topic_feeds, _related, _wiki_search


CAPABILITIES = (
    Capability(
        "search", "关键词搜索：综合 / 帖子 / 游戏（可筛排序、时间、游戏类型、筛选词）", _search,
        params=(
            param("keyword", required=True, help="搜索关键词"),
            param("search_type", default="general", help="general / link / game"),
            param("limit", int, default=20, help="每页条数 1..50"),
            param("offset", int, default=0, help="偏移，翻页用"),
            param("sort", default="", help="default / create_date / award_num / comment_num"),
            param("time_range", default="", help="仅帖子生效：7d / 30d / 180d / 360d"),
            param("game_type", default="", help="游戏类型过滤（pc / mobile / console 等）"),
            param("filter_tag", default="", help="筛选词（来自搜索结果中的 filter_tag）"),
        ),
    ),
    Capability(
        "suggest", "搜索框联想词", _suggest,
        params=(
            param("keyword", required=True, help="已输入的关键词"),
            param("limit", int, default=10, help="最多返回条数"),
        ),
    ),
    Capability(
        "hot_search", "搜索页热搜词 / 推荐词", _hot_search,
        params=(param("limit", int, default=10, help="最多返回条数"),),
    ),
    Capability(
        "feed", "首页推荐流（帖子）", _feed,
        params=(
            param("limit", int, default=20, help="最多返回条数"),
            param("offset", int, default=0, help="偏移，按 10 条/页翻页"),
        ),
    ),
    Capability("banner", "社区轮播：热门板块 / 已订阅板块", _banner),
    Capability("topic_categories", "社区树：近期热门 / 为你推荐 / 我的偏好板块", _topic_categories),
    Capability(
        "topic_menu", "板块详情页顶部菜单", _topic_menu,
        params=(param("topic_id", int, required=True, help="板块 id"),),
    ),
    Capability(
        "topic_feeds", "板块帖子流", _topic_feeds,
        params=(
            param("topic_id", int, required=True, help="板块 id"),
            param("limit", int, default=20, help="每页条数 1..50"),
            param("offset", int, default=0, help="偏移"),
            param("sort", default="", help="排序 key（取返回的 sort_options，如 hot-rank）"),
        ),
    ),
    Capability(
        "related", "帖子相关推荐：相似帖 + 相关板块", _related,
        params=(
            param("link_id", required=True, help="帖子 id"),
            param("limit", int, default=10, help="每类最多返回条数"),
        ),
    ),
    Capability(
        "wiki_search", "Wiki（攻略站）搜索", _wiki_search,
        params=(
            param("keyword", required=True, help="搜索关键词"),
            param("limit", int, default=20, help="每页条数 1..50"),
            param("offset", int, default=0, help="偏移"),
        ),
    ),
)
