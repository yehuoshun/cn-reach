from tests.test_bili_site import Recorder, SEASON, run
import unittest
from unittest import mock
from adapters.bilibili import client as C
from adapters.bilibili.capabilities import site as S


from tests._bili_site_fixtures import (ART_LIST, ARTICLE_RANK, BANGUMI_LIST, HOME_FEED, LIVE_ROOMS, LIVE_STREAM, POPULAR_SERIES, RANK, RELATION, TIMELINE, FOLDER_LIST)

# ───────────────────────── 番剧 ─────────────────────────

class SeasonTest(unittest.TestCase):
    def test_reads_result_field(self):
        rec = Recorder(SEASON)
        with mock.patch.object(C, "get_json", rec):
            out = run("season", season_id=47836)
        self.assertIn("/pgc/view/web/season?season_id=47836", rec.urls[0])
        self.assertEqual(out["title"], "鬼灭之刃 柱训练篇")
        self.assertEqual(out["total"], 8)
        self.assertEqual(out["status"], "已完结, 全8话")
        self.assertTrue(out["finished"])
        self.assertEqual(out["pub_time"], "2024-06-22 20:00")
        self.assertEqual(out["rating"]["score"], 9.7)
        self.assertEqual(out["stats"]["view"], 265200354)
        self.assertEqual(out["areas"], ["日本"])
        self.assertEqual(out["up"]["name"], "哔哩哔哩番剧")
        ep = out["episodes"][0]
        self.assertEqual(ep["duration"], 2938)          # 毫秒 → 秒
        self.assertEqual(ep["duration_hms"], "48:58")
        self.assertEqual(ep["pubdate"], "2024-06-22 20:00")
        self.assertEqual(ep["url"], "https://www.bilibili.com/bangumi/play/ep826497")

    def test_by_ep_id(self):
        rec = Recorder(SEASON)
        with mock.patch.object(C, "get_json", rec):
            out = run("season", ep_id=826497)
        self.assertIn("ep_id=826497", rec.urls[0])
        self.assertEqual(out["season_id"], 47836)        # 服务端会带回 season_id

    def test_requires_one_of_ids(self):
        with self.assertRaises(C.BiliError):
            run("season")

    def test_missing_raises(self):
        with mock.patch.object(C, "get_json", Recorder({"code": -404, "result": None})):
            with self.assertRaises(C.BiliError) as cm:
                run("season", season_id=1)
        self.assertEqual(cm.exception.kind, "not_found")




class BangumiTimelineTest(unittest.TestCase):
    def test_timeline_normalized(self):
        rec = Recorder(TIMELINE)
        with mock.patch.object(C, "get_json", rec):
            out = run("bangumi_timeline", types=1, before=2, after=4)
        self.assertIn("/pgc/web/timeline?types=1&before=2&after=4", rec.urls[0])
        self.assertEqual(out["count"], 1)
        self.assertEqual(out["episode_count"], 1)
        self.assertEqual(out["type_text"], "番剧")
        ep = out["days"][0]["episodes"][0]
        self.assertEqual(ep["title"], "番甲")
        self.assertEqual(ep["url"], "https://www.bilibili.com/bangumi/play/ep8558174")
        self.assertTrue(out["days"][0]["is_today"])


class BangumiRankTest(unittest.TestCase):
    def test_rank_normalized(self):
        rec = Recorder(RANK)
        with mock.patch.object(C, "get_json", rec):
            out = run("bangumi_rank", day=3, season_type=1, limit=10)
        self.assertIn("/pgc/season/rank/web/list?day=3&season_type=1", rec.urls[0])
        self.assertEqual(out["count"], 1)
        it = out["items"][0]
        self.assertEqual(it["rank"], 1)
        self.assertEqual(it["rating"], 9.7)
        self.assertEqual(it["new_ep"], "更新至第 10 话")
        self.assertEqual(it["url"], "https://www.bilibili.com/bangumi/play/ss33001")

    def test_limit_applied(self):
        payload = {"code": 0, "data": {"list": [RANK["data"]["list"][0]] * 5}}
        with mock.patch.object(C, "get_json", Recorder(payload)):
            out = run("bangumi_rank", limit=2)
        self.assertEqual(out["count"], 2)
