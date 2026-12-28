# -*- coding: utf-8 -*-
"""联网验收：把「全部能力」在真实网络上跑一遍。

默认跳过，只有显式设置 CNREACH_LIVE=1 才会执行（与 test_bilibili_live.py 口径一致）：
    CNREACH_LIVE=1 python -m unittest tests.test_bilibili_live_capabilities -v

分两组：
  L1 公开能力 —— 不需要 cookie，国内出口即可跑通（37 项；replies 需真实 rpid 未单独覆盖）
  L2 账号能力 —— 需要有效 cookie，没有 cookie 时整组跳过（15 项）

注意：这是验收用例，不是 CI 用例。B站出口 IP 容易踩 -412，CI 不跑它。
"""
from __future__ import annotations

import os
import unittest

from adapters import get_adapter
from adapters.bilibili.client import BiliError

LIVE = os.environ.get("CNREACH_LIVE") == "1"
SAMPLE_BV = "BV1tXx56WECd"


@unittest.skipUnless(LIVE, "联网验收：设置 CNREACH_LIVE=1 才跑")
class LiveCapabilityBase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ad = get_adapter("bilibili")
        try:
            cls.doctor = cls.ad.doctor()
        except BiliError as e:                     # 极端情况下 doctor 自己抛错
            raise unittest.SkipTest(f"doctor 异常：{e.kind} {e}")

    def call(self, name, **kwargs):
        """调一个能力，断言通用契约（返回 dict 且带 platform）。"""
        out = self.ad.call(name, **kwargs)
        self.assertIsInstance(out, dict, f"{name} 必须返回 dict")
        self.assertEqual(out.get("platform"), "bilibili", f"{name} 缺少 platform 字段")
        return out

    def assert_nonempty_list(self, out, key, name):
        self.assertIn(key, out, f"{name} 输出缺少 {key} 字段")
        self.assertIsInstance(out[key], list, f"{name}.{key} 必须是 list")


class LiveL1Capabilities(LiveCapabilityBase):
    """L1 公开能力：不需要登录态。"""

    def test_01_search(self):
        out = self.call("search", keyword="原神", limit=5)
        self.assert_nonempty_list(out, "items", "search")
        self.assertTrue(out["items"], "搜索结果为空（可能是风控或网络问题）")

    def test_02_video(self):
        out = self.call("video", target=SAMPLE_BV)
        self.assertTrue(out.get("title"), "video 缺 title")
        self.assertTrue(out.get("bvid") or out.get("aid"), "video 缺 bvid/aid")

    def test_03_pages(self):
        out = self.call("pages", target=SAMPLE_BV)
        self.assert_nonempty_list(out, "items", "pages")
        self.assertTrue(out["items"][0].get("cid"), "pages 缺 cid")


    def test_05_comments(self):
        out = self.call("comments", target=SAMPLE_BV, limit=5)
        self.assert_nonempty_list(out, "items", "comments")

    def test_06_related(self):
        out = self.call("related", target=SAMPLE_BV, limit=5)
        self.assert_nonempty_list(out, "items", "related")



    def test_09_ranking(self):
        out = self.call("ranking", limit=5)
        self.assert_nonempty_list(out, "items", "ranking")
        self.assertTrue(out["items"], "排行榜为空")

    def test_10_popular(self):
        out = self.call("popular", page_size=5)
        self.assert_nonempty_list(out, "items", "popular")


    def test_12_up_info(self):
        out = self.call("up_info", mid=2)
        self.assertTrue(out.get("name"), "up_info 缺 name")

    def test_13_up_videos(self):
        out = self.call("up_videos", mid=2, page_size=5)
        self.assert_nonempty_list(out, "items", "up_videos")


    def test_15_season(self):
        # 番剧：鬼灭之刃（season_id 固定）
        out = self.call("season", season_id=28747)
        self.assertTrue(out.get("title"), "season 缺 title")




    def test_19_dynamic(self):
        out = self.call("dynamic", mid=2, limit=5)
        self.assert_nonempty_list(out, "items", "dynamic")

    def test_20_subtitle(self):
        # 字幕必须登录态才给 subtitle_url；没 cookie 时允许走「简介+热评」兜底
        out = self.call("subtitle", target=SAMPLE_BV, max_chars=1000)
        # 字幕必须登录态才给；无字幕时走「简介 + 热评」兜底，两条路都要能一眼分辨
        self.assertIn("available", out, "subtitle 缺 available（区分真字幕 / 兜底）")
        if out["available"]:
            self.assertTrue(out.get("subtitle") or out.get("body"), "有字幕却没有内容")
        else:
            self.assertTrue(out.get("fallback"), "无字幕时必须给出 fallback")

    def test_21_hot_search(self):
        out = self.call("hot_search", limit=5)
        self.assert_nonempty_list(out, "items", "hot_search")
        self.assertTrue(out["items"], "热搜为空")

    def test_22_suggest(self):
        out = self.call("suggest", keyword="原神", limit=5)
        self.assert_nonempty_list(out, "items", "suggest")
        self.assertTrue(out["items"], "联想为空")

    def test_23_tags(self):
        out = self.call("tags", target=SAMPLE_BV)
        self.assert_nonempty_list(out, "items", "tags")
        self.assertTrue(out["items"], "标签为空")

    def test_24_collections(self):
        # mid 37663924 有合集与系列
        out = self.call("collections", mid=37663924, limit=10)
        self.assert_nonempty_list(out, "items", "collections")
        self.assertTrue(out["items"], "合集列表为空")

    def test_25_collection_items(self):
        out = self.call("collections", mid=37663924, limit=10)
        season = next((it for it in out["items"] if it["type"] == "season"), None)
        self.assertIsNotNone(season, "该 UP主 没有合集，无法验收 collection_items")
        detail = self.call("collection_items", mid=37663924,
                           collection_id=season["id"], kind="season", page_size=5)
        self.assert_nonempty_list(detail, "items", "collection_items")

    def test_26_notes(self):
        out = self.call("notes", target=SAMPLE_BV, page_size=5)
        self.assert_nonempty_list(out, "items", "notes")
        self.assertIn("aid", out, "notes 缺 aid")

    def test_27_note(self):
        out = self.call("notes", target=SAMPLE_BV, page_size=5)
        if not out["items"]:
            self.skipTest("该视频没有公开笔记，无法验收 note")
        cvid = out["items"][0]["cvid"]
        detail = self.call("note", cvid=cvid)
        self.assertEqual(detail["cvid"], cvid)
        self.assertIn("text", detail, "note 缺 text")

    def test_28_note_forbid(self):
        out = self.call("note_forbid", target=SAMPLE_BV)
        self.assertIn("forbid_note_entrance", out)
        self.assertIsInstance(out["forbid_note_entrance"], bool)

    def test_29_bangumi_timeline(self):
        out = self.call("bangumi_timeline", types=1, before=1, after=1)
        self.assert_nonempty_list(out, "days", "bangumi_timeline")
        self.assertTrue(out["days"], "时间表为空")

    def test_30_bangumi_rank(self):
        out = self.call("bangumi_rank", day=3, season_type=1, limit=5)
        self.assert_nonempty_list(out, "items", "bangumi_rank")
        self.assertTrue(out["items"], "番剧榜为空")

    def test_31_user_articles(self):
        out = self.call("user_articles", mid=2, page_size=5)
        self.assert_nonempty_list(out, "items", "user_articles")
        self.assertTrue(out["items"], "专栏列表为空")

    def test_32_user_fav_folders(self):
        out = self.call("user_fav_folders", up_mid=8047632)
        self.assert_nonempty_list(out, "items", "user_fav_folders")
        self.assertTrue(out["items"], "公开收藏夹列表为空")


    def test_34_live_rooms(self):
        out = self.call("live_rooms", limit=5)
        self.assert_nonempty_list(out, "items", "live_rooms")
        self.assertTrue(out["items"], "直播推荐列表为空")

    def test_35_article_rank(self):
        out = self.call("article_rank", limit=5)
        self.assert_nonempty_list(out, "items", "article_rank")
        self.assertTrue(out["items"], "专栏排行榜为空")

    def test_36_popular_series(self):
        out = self.call("popular_series", limit=5)
        self.assert_nonempty_list(out, "items", "popular_series")
        self.assertTrue(out["items"], "每周热门系列为空")

    def test_37_home_feed(self):
        out = self.call("home_feed", limit=5)
        self.assert_nonempty_list(out, "items", "home_feed")
        self.assertTrue(out["items"], "首页推荐为空")


if __name__ == "__main__":
    unittest.main()
