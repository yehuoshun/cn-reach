# -*- coding: utf-8 -*-
"""小黑盒匿名只读能力的联网冒烟（默认跳过；CNREACH_LIVE=1 才跑）。

注意：匿名接口对频率敏感，这里只取少量公开接口（客户端已内置 0.8s 节流）。
"""
from __future__ import annotations

import os
import unittest

from adapters.heybox.adapter import HeyBoxAdapter

LIVE = os.environ.get("CNREACH_LIVE") == "1"


@unittest.skipUnless(LIVE, "联网用例；设置 CNREACH_LIVE=1 后运行")
class HeyBoxLiveTest(unittest.TestCase):
    def setUp(self):
        self.ad = HeyBoxAdapter()

    def test_suggest(self):
        out = self.ad.call("suggest", keyword="黑神话")
        self.assertEqual(out["platform"], "heybox")
        self.assertGreater(out["count"], 0)

    def test_feed(self):
        out = self.ad.call("feed", limit=5)
        self.assertEqual(out["platform"], "heybox")
        self.assertGreater(out["count"], 0)

    def test_hot_games(self):
        out = self.ad.call("hot_games", limit=5)
        self.assertEqual(out["platform"], "heybox")
        self.assertGreater(out["count"], 0)

    def test_game_detail(self):
        hot = self.ad.call("hot_games", limit=1)
        appid = hot["items"][0]["appid"]
        detail = self.ad.call("game", appid=appid)
        self.assertEqual(detail["platform"], "heybox")
        self.assertTrue(detail["name"])

    def test_match_games(self):
        out = self.ad.call("match_games")
        self.assertEqual(out["platform"], "heybox")
        self.assertGreater(out["count"], 0)


if __name__ == "__main__":
    unittest.main()
