from tests.test_bili_content import FakeAdapter, router
import json
import unittest
import urllib.error
import zlib
from unittest import mock
from adapters.bilibili import client as C
from adapters.bilibili.capabilities import CAPABILITIES as REG
from adapters.bilibili.capabilities import catalog, content


class CollectionsTest(unittest.TestCase):
    PAYLOAD = {"data": {
        "items_lists": {
            "seasons_list": [{"meta": {"season_id": 111, "title": "合集A", "cover": "c",
                                       "description": "说明", "total": 3, "mid": 9,
                                       "ptime": 1793563792}}],
            "series_list": [{"meta": {"series_id": 222, "title": "系列B", "total": 2}}],
        },
        "page": {"page_num": 1, "page_size": 20, "total": 2},
    }}

    def test_collections_normalized(self):
        with mock.patch.object(C, "get_json",
                               router([("seasons_series_list", self.PAYLOAD)])):
            out = content._collections(FakeAdapter(), 9)
        self.assertEqual(out["count"], 2)
        self.assertEqual(out["total"], 2)
        s, r = out["items"]
        self.assertEqual((s["id"], s["type"], s["title"]), (111, "season", "合集A"))
        self.assertEqual(s["url"], "https://space.bilibili.com/9/lists/111?type=season")
        self.assertEqual(s["ptime"], "2026-11-02")
        self.assertEqual((r["id"], r["type"], r["title"]), (222, "series", "系列B"))
        self.assertEqual(r["mid"], 9)                        # mid 取入参兜底

    def test_collections_limit(self):
        with mock.patch.object(C, "get_json",
                               router([("seasons_series_list", self.PAYLOAD)])):
            out = content._collections(FakeAdapter(), 9, limit=1)
        self.assertEqual(out["count"], 1)


class CollectionItemsTest(unittest.TestCase):
    ARCHIVES = {"data": {
        "archives": [{"bvid": "BV1aaa", "aid": 1, "title": "A<em>B</em>", "pic": "p",
                      "duration": 100, "pubdate": 1793563792,
                      "stat": {"view": 10, "danmaku": 2}}],
        "page": {"num": 1, "size": 5, "total": 9},
    }}

    def test_season_items_normalized(self):
        calls = []
        def fake_get(url, cookie="", **kw):
            calls.append(url)
            return self.ARCHIVES
        with mock.patch.object(C, "get_json", side_effect=fake_get):
            out = content._collection_items(FakeAdapter(), 9, 111, kind="season")
        self.assertIn("seasons_archives_list", calls[0])
        self.assertIn("season_id=111", calls[0])
        self.assertEqual(out["kind"], "season")
        self.assertEqual(out["total"], 9)
        it = out["items"][0]
        self.assertEqual(it["id"], "BV1aaa")
        self.assertEqual(it["title"], "AB")
        self.assertEqual(it["stats"], {"view": 10, "danmaku": 2})

    def test_series_items_normalized(self):
        calls = []
        def fake_get(url, cookie="", **kw):
            calls.append(url)
            return self.ARCHIVES
        with mock.patch.object(C, "get_json", side_effect=fake_get):
            out = content._collection_items(FakeAdapter(), 9, 1462496, kind="series")
        self.assertIn("/x/series/archives", calls[0])
        self.assertIn("series_id=1462496", calls[0])
        self.assertEqual(out["kind"], "series")
        self.assertEqual(out["total"], 9)

    def test_invalid_kind_raises(self):
        with self.assertRaises(C.BiliError) as cm:
            content._collection_items(FakeAdapter(), 9, 111, kind="bad")
        self.assertEqual(cm.exception.kind, "api")
