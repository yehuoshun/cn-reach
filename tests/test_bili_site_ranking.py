from tests.test_bili_site import FakeAdapter, Recorder, V1, V2, run
import unittest
from unittest import mock
from adapters.bilibili import client as C
from adapters.bilibili.capabilities import site as S


class RankingTest(unittest.TestCase):
    def test_normalizes_and_limits(self):
        rec = Recorder({"code": 0, "data": {"note": "综合质量", "list": [V1, V2]}})
        with mock.patch.object(C, "get_json", rec):
            out = run("ranking", FakeAdapter("CK"), limit=1)
        self.assertIn("/x/web-interface/ranking/v2?rid=0&type=all", rec.urls[0])
        self.assertEqual(rec.cookies[0], "CK")          # cookie 由 adapter 注入
        self.assertEqual(out["platform"], "bilibili")
        self.assertEqual(out["count"], 1)
        self.assertEqual(out["note"], "综合质量")
        it = out["items"][0]
        self.assertEqual(it["title"], "标题甲")
        self.assertEqual(it["author"], "UP甲")
        self.assertEqual(it["url"], "https://www.bilibili.com/video/BV1aaa1111aa")
        self.assertEqual(it["pubdate"], "2023-11-15 06:13")
        self.assertEqual(it["duration_hms"], "04:16")
        self.assertEqual(it["stats"]["view"], 100)

    def test_empty_raises(self):
        with mock.patch.object(C, "get_json", Recorder({"code": 0, "data": {"list": []}})):
            with self.assertRaises(C.BiliError) as cm:
                run("ranking")
        self.assertEqual(cm.exception.kind, "not_found")


class PopularTest(unittest.TestCase):
    def test_url_and_no_more(self):
        rec = Recorder({"code": 0, "data": {"list": [V1], "no_more": 1}})
        with mock.patch.object(C, "get_json", rec):
            out = run("popular", page=2, page_size=5)
        self.assertIn("/x/web-interface/popular?pn=2&ps=5", rec.urls[0])
        self.assertTrue(out["no_more"])
        self.assertEqual(out["count"], 1)

    def test_empty_raises(self):
        with mock.patch.object(C, "get_json", Recorder({"code": 0, "data": {}})):
            with self.assertRaises(C.BiliError) as cm:
                run("popular")
        self.assertEqual(cm.exception.kind, "not_found")
