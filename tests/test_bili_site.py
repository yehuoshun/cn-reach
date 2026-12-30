# -*- coding: utf-8 -*-
"""site.py（L1 站点结构能力）离线单测 —— 全部 mock 掉请求层，零第三方依赖、不联网。

运行：
    PYTHONPATH=. PYTHONUTF8=1 python -m unittest discover -s tests -t .
"""
import unittest
from unittest import mock

from adapters.bilibili import client as C
from adapters.bilibili.capabilities import site as S

# ───────────────────────── 夹具 ─────────────────────────

V1 = {
    "aid": 1, "bvid": "BV1aaa1111aa", "title": '<em class="keyword">标题</em>甲',
    "owner": {"mid": 9, "name": "UP甲"},
    "stat": {"view": 100, "danmaku": 5, "reply": 3, "favorite": 2,
             "coin": 1, "share": 0, "like": 7},
    "pubdate": 1700000000, "duration": 256, "tname": "动画", "pic": "http://x/1.jpg",
}
V2 = {
    "aid": 2, "bvid": "BV1bbb2222bb", "title": "第二条", "owner": {"mid": 10, "name": "UP乙"},
    "stat": {"view": 200}, "pubdate": 0, "duration": 3725, "tname": "游戏", "pic": "http://x/2.jpg",
}

SEASON = {"code": 0, "result": {
    "season_id": 47836, "season_title": "鬼灭之刃 柱训练篇", "title": "鬼灭之刃 柱训练篇",
    "total": 8, "type": 1, "new_ep": {"desc": "已完结, 全8话"},
    "publish": {"is_finish": 1, "pub_time": "2024-06-22 20:00:00"},
    "rating": {"score": 9.7, "count": 7591},
    "stat": {"views": 265200354, "danmakus": 1925946, "favorites": 17701586,
             "coins": 596569, "likes": 2243132, "reply": 50127, "share": 52966,
             "follow_text": "2020.7万系列追番"},
    "areas": [{"name": "日本"}], "styles": [{"name": "热血"}],
    "up_info": {"mid": 1, "uname": "哔哩哔哩番剧", "avatar": "a.png"},
    "link": "https://www.bilibili.com/bangumi/play/ss47836",
    "episodes": [{"id": 826497, "ep_id": 826497, "title": "1", "long_title": "为了消灭",
                  "pub_time": 1719057600, "duration": 2938060, "bvid": "BV15i421v7FQ"}],
}}

ART_VIEW = {"code": 0, "data": {
    "id": 53711426, "title": "夜间突发", "summary": "摘要",
    "content": "<h1>标题</h1><p>正文一</p><p>正文二</p>",
    "publish_time": 1700000000, "image_urls": ["a", "b"], "banner_url": "b.jpg",
    "category": {"id": 42, "name": "全部笔记"},
}}
ART_INFO = {"code": 0, "data": {"stats": {"view": 251345, "like": 3132, "coin": 65,
                                          "favorite": 286, "reply": 241, "share": 2}}}

DYN = {"code": 0, "data": {
    "offset": "1163608706112290850", "has_more": True,
    "items": [
        {"id_str": "1265772221318561798", "type": "DYNAMIC_TYPE_AV",
         "modules": {
             "module_author": {"name": "碧诗", "mid": 2, "pub_ts": 1700000000},
             "module_stat": {"like": {"count": 10}, "comment": {"count": 2},
                             "forward": {"count": 1}},
             "module_dynamic": {"desc": {"text": "今天的视频"},
                                "major": {"type": "MAJOR_TYPE_ARCHIVE",
                                          "archive": {"title": "视频标题", "bvid": "BV1x",
                                                      "jump_url": "//www.bilibili.com/video/BV1x"}}},
         }},
        {"id_str": "2", "type": "DYNAMIC_TYPE_WORD",
         "modules": {
             "module_author": {"name": "碧诗", "mid": 2,
                               "publish_time": "2024-01-01 12:00:00"},
             "module_dynamic": {"desc": {"text": "纯文字动态内容"}},
         }},
    ],
}}


class FakeAdapter:
    """只提供 handler 真正会用的两个属性。"""

    name = "bilibili"

    def __init__(self, cookie=""):
        self.cookie = cookie


class Recorder:
    """记录请求并依次吐出预置响应，用来同时断言「打了哪个 URL」和「怎么解析」。

    兼容两种调用形状：get_json(url, cookie) 与 wbi_get(url, params, cookie)。
    """

    def __init__(self, *payloads):
        self.payloads = list(payloads)
        self.urls = []
        self.cookies = []
        self.params = []

    def __call__(self, url, *args, **kw):
        self.urls.append(url)
        if args and isinstance(args[0], dict):        # wbi_get：第二个位置参数是 params
            self.params.append(args[0])
            cookie = args[1] if len(args) > 1 else kw.get("cookie", "")
        else:                                         # get_json：第二个位置参数是 cookie
            cookie = args[0] if args else kw.get("cookie", "")
        self.cookies.append(cookie)
        if not self.payloads:
            raise AssertionError(f"多余请求：{url}")
        return self.payloads.pop(0)


def cap(name):
    for c in S.CAPABILITIES:
        if c.name == name:
            return c
    raise AssertionError(f"没有能力 {name}")


def run(name, ad=None, **kwargs):
    return cap(name).run(ad or FakeAdapter(), **kwargs)


# ───────────────────────── 渲染小工具 ─────────────────────────

class HelperTest(unittest.TestCase):
    def test_bj_time_is_timezone_independent(self):
        # 1700000000 = 2023-11-14 22:13:20 UTC = 2023-11-15 06:13:20 北京时间
        self.assertEqual(S._bj_time(1700000000), "2023-11-15 06:13")
        self.assertEqual(S._bj_time(0), "1970-01-01 08:00")

    def test_time_returns_none_for_empty(self):
        self.assertIsNone(S._time(0))
        self.assertIsNone(S._time(None))
        self.assertEqual(S._time(1700000000, "%Y-%m-%d"), "2023-11-15")

    def test_clip_drops_zero_placeholders(self):
        # 没开播时直播接口给的就是这个占位串
        self.assertIsNone(S._clip("0000-00-00 00:00:00"))
        self.assertIsNone(S._clip(""))
        self.assertEqual(S._clip("2024-06-22 20:00:00"), "2024-06-22 20:00")

    def test_fix_url(self):
        self.assertEqual(S._fix_url("//www.bilibili.com/video/BV1x"),
                         "https://www.bilibili.com/video/BV1x")
        self.assertEqual(S._fix_url("http://www.bilibili.com/x"),
                         "https://www.bilibili.com/x")
        self.assertIsNone(S._fix_url(""))

    def test_dur(self):
        self.assertEqual(S._dur(256), "04:16")
        self.assertEqual(S._dur(3725), "1:02:05")
        self.assertEqual(S._dur(None), "00:00")

    def test_clean_strips_tags_and_unescapes(self):
        self.assertEqual(S._clean('<em class="keyword">爱莉</em>希雅'), "爱莉希雅")
        self.assertEqual(S._clean("A &amp; B"), "A & B")
        self.assertEqual(S._clean(None), "")



# ───────────────────────── 注册表 ─────────────────────────

class RegistryTest(unittest.TestCase):
    NAMES = ["ranking", "popular", "up_info", "up_videos", "season", "dynamic",
             "bangumi_timeline", "bangumi_rank", "user_articles",
             "user_fav_folders", "live_rooms",
             "article_rank", "popular_series", "home_feed"]
    AUTH_NAMES = set()

    def test_fourteen_capabilities(self):
        self.assertEqual([c.name for c in S.CAPABILITIES], self.NAMES)
        self.assertEqual(len(self.NAMES), 14)
        for c in S.CAPABILITIES:
            self.assertTrue(c.summary.strip(), f"{c.name} 缺中文说明")
            self.assertEqual(c.auth, c.name in self.AUTH_NAMES,
                             f"{c.name} 的登录态标记不对")
            self.assertFalse(c.mutating)

    def test_registered_in_global_table(self):
        from adapters.bilibili.capabilities import CAPABILITIES
        for name in self.NAMES:
            self.assertIn(name, CAPABILITIES)

    def test_required_params(self):
        season = {p.name: p for p in cap("season").params}
        self.assertFalse(season["season_id"].required)
        self.assertFalse(season["ep_id"].required)
        self.assertEqual({p.name for p in cap("dynamic").params},
                         {"mid", "offset", "limit"})

    def test_unknown_param_rejected(self):
        with self.assertRaises(ValueError):
            cap("ranking").bind(nope=1)


# ───────────────────────── 排行 / 热门 / 分区 ─────────────────────────
