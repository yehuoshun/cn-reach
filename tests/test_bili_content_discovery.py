from tests.test_bili_content import FakeAdapter, SAMPLE_BV, router
import json
import unittest
import urllib.error
import zlib
from unittest import mock
from adapters.bilibili import client as C
from adapters.bilibili.capabilities import CAPABILITIES as REG
from adapters.bilibili.capabilities import catalog, content


# ───────────────────────── 相关推荐 / 在线人数 ─────────────────────────


class RelatedTest(unittest.TestCase):
    RAW = {"data": [
        {"bvid": "BV1aaa", "title": "A<em>B</em>", "owner": {"name": "up1"},
         "duration": 153, "pubdate": 1793563792,
         "stat": {"view": 100, "danmaku": 5, "like": 9}},
        {"bvid": "BV1bbb", "title": "第二条", "owner": {"name": "up2"},
         "duration": 60, "pubdate": 0, "stat": {"view": 1}},
    ]}

    def test_related_normalized_and_limited(self):
        with mock.patch.object(C, "get_json", router([("/archive/related", self.RAW)])):
            out = content._related(FakeAdapter(), SAMPLE_BV, limit=1)
        self.assertEqual(out["count"], 1)
        it = out["items"][0]
        self.assertEqual(it["id"], "BV1aaa")
        self.assertEqual(it["title"], "AB")
        self.assertEqual(it["author"], "up1")
        self.assertEqual(it["url"], "https://www.bilibili.com/video/BV1aaa")
        self.assertEqual(it["duration_hms"], "02:33")
        self.assertEqual(it["pubdate"], "2026-11-02")

    def test_related_empty_raises(self):
        with mock.patch.object(C, "get_json", router([("/archive/related", {"data": []})])):
            with self.assertRaises(C.BiliError) as cm:
                content._related(FakeAdapter(), SAMPLE_BV)
        self.assertEqual(cm.exception.kind, "not_found")


class HotSearchTest(unittest.TestCase):
    def test_hot_search_normalized(self):
        payload = {"data": {"trending": {
            "title": "热搜", "trackid": "t1",
            "list": [
                {"keyword": "a", "show_name": "<em>A</em>热搜", "heat_score": 100},
                {"keyword": "b", "show_name": "", "heat_score": "200"},
            ]}}}
        with mock.patch.object(C, "get_json", router([("search/square", payload)])):
            out = content._hot_search(FakeAdapter(), limit=1)
        self.assertEqual(out["count"], 1)
        self.assertEqual(out["title"], "热搜")
        it = out["items"][0]
        self.assertEqual(it["keyword"], "a")
        self.assertEqual(it["title"], "A热搜")
        self.assertEqual(it["heat_score"], 100)

    def test_hot_search_skips_empty_keyword(self):
        payload = {"data": {"trending": {"list": [{"show_name": "无名"}, {"keyword": "k"}]}}}
        with mock.patch.object(C, "get_json", router([("search/square", payload)])):
            out = content._hot_search(FakeAdapter())
        self.assertEqual(out["count"], 1)
        self.assertEqual(out["items"][0]["title"], "k")


class SuggestTest(unittest.TestCase):
    def test_suggest_normalized(self):
        payload = {"result": {"tag": [
            {"value": "原神", "term": "原神", "name": "<em>原神</em>", "type": "video", "spid": 1},
            {"value": "", "term": "", "name": "空词应被丢弃"},
        ]}}
        with mock.patch.object(C, "get_json", router([("suggest?", payload)])):
            out = content._suggest(FakeAdapter(), "原", limit=5)
        self.assertEqual(out["count"], 1)
        it = out["items"][0]
        self.assertEqual(it["term"], "原神")
        self.assertEqual(it["name"], "原神")
        self.assertEqual(it["type"], "video")


class TagsTest(unittest.TestCase):
    def test_tags_normalized(self):
        payload = {"data": [
            {"tag_id": 1, "tag_name": "<em>游戏</em>", "cover": "c", "content": "d",
             "type": "old_channel", "ctime": 1793563792, "likes": 3, "hates": 1,
             "is_atten": True, "count": {"view": 10, "use": 2, "atten": 5}},
            {"tag_id": None, "tag_name": "无 id 也保留"},
        ]}
        with mock.patch.object(C, "get_json", router([("/tag/archive/tags", payload)])):
            out = content._tags(FakeAdapter(), SAMPLE_BV)
        self.assertEqual(out["count"], 2)
        it = out["items"][0]
        self.assertEqual(it["id"], 1)
        self.assertEqual(it["name"], "游戏")
        self.assertEqual(it["count"], {"view": 10, "use": 2, "atten": 5})
        self.assertTrue(it["is_atten"])
        self.assertEqual(it["ctime"], "2026-11-02")
