from tests.test_bilibili_unit import VIEW
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock
from adapters.bilibili import adapter as A
from adapters.bilibili import client as C
from adapters.bilibili.adapter import BilibiliAdapter, _bj_time, _clean, _ts


class DoctorTest(unittest.TestCase):
    def test_doctor_ok(self):
        with mock.patch.object(A.client, "nav_info",
                               return_value={"isLogin": True, "uname": "u",
                                             "level_info": {"current_level": 2}}), \
             mock.patch.object(A.client, "wbi_mix", return_value="MIX"):
            out = BilibiliAdapter(cookie="x").doctor()
        self.assertTrue(out["ok"])
        self.assertTrue(out["logged_in"])
        self.assertEqual(out["user"], "u")
        self.assertTrue(out["wbi"])

    def test_doctor_reports_error(self):
        with mock.patch.object(A.client, "nav_info",
                               side_effect=C.BiliError("boom", kind="network")):
            out = BilibiliAdapter(cookie="x").doctor()
        self.assertFalse(out["ok"])
        self.assertEqual(out["kind"], "network")


class SearchTest(unittest.TestCase):
    RAW = {"data": {"result": [
        {"bvid": "BV1aaa", "title": '<em class="keyword">爱莉</em>希雅', "author": "up1",
         "play": 100, "video_review": 5, "duration": "0:26", "pubdate": 1700000000,
         "description": "desc"},
        {"bvid": "BV1bbb", "title": "第二条", "author": "up2", "play": 200,
         "video_review": 1, "duration": "1:00", "pubdate": 0, "description": ""},
        {"bvid": None, "title": "无 bvid 应被丢弃"},
    ]}}

    def test_search_normalizes_and_limits(self):
        calls = []
        def fake_get(url, cookie="", **kw):
            calls.append(url)
            return self.RAW
        with mock.patch.object(A, "get_json", side_effect=fake_get):
            out = BilibiliAdapter(cookie="").search("爱莉希雅", limit=1)
        self.assertIn("/x/web-interface/search/type", calls[0])
        self.assertNotIn("wbi", calls[0])
        self.assertIn("search_type=video", calls[0])
        self.assertIn("order=totalrank", calls[0])
        self.assertEqual(out["count"], 1)
        self.assertEqual(out["search_type"], "video")
        it = out["items"][0]
        self.assertEqual(it["id"], "BV1aaa")
        self.assertEqual(it["title"], "爱莉希雅")           # HTML 标签被清掉
        self.assertEqual(it["url"], "https://www.bilibili.com/video/BV1aaa")
        self.assertEqual(it["pubdate"], "2023-11-15")

    def test_search_no_result_raises(self):
        with mock.patch.object(A, "get_json", return_value={"data": {"result": None}}):
            with self.assertRaises(C.BiliError) as cm:
                BilibiliAdapter(cookie="").search("x")
        self.assertEqual(cm.exception.kind, "not_found")

    def test_search_user_type(self):
        payload = {"data": {"result": [
            {"mid": 9, "uname": "<em>UP</em>主", "usign": "签名", "fans": 5,
             "videos": 2, "level": 3, "room_id": 100, "is_live": True,
             "upic": "u.jpg"},
        ]}}
        calls = []
        def fake_get(url, cookie="", **kw):
            calls.append(url)
            return payload
        with mock.patch.object(A, "get_json", side_effect=fake_get):
            out = BilibiliAdapter(cookie="").search("UP", search_type="user")
        self.assertIn("search_type=bili_user", calls[0])
        self.assertEqual(out["search_type"], "user")
        it = out["items"][0]
        self.assertEqual((it["id"], it["title"]), (9, "UP主"))
        self.assertEqual(it["url"], "https://space.bilibili.com/9")
        self.assertTrue(it["live"])

    def test_search_live_dict_buckets(self):
        payload = {"data": {"result": {
            "live_room": [{"roomid": 5, "title": "直播间", "uname": "主播", "uid": 7,
                           "online": 9, "cover": "c.jpg", "cate_name": "游戏"}],
            "live_user": [{"uid": 8, "uname": "主播二", "roomid": 6, "is_live": False,
                           "uface": "f.jpg", "cate_name": "娱乐"}],
        }}}
        with mock.patch.object(A, "get_json", return_value=payload):
            out = BilibiliAdapter(cookie="").search("直播", search_type="live")
        self.assertEqual(out["count"], 2)
        by_id = {it["id"]: it for it in out["items"]}
        self.assertEqual(by_id[5]["url"], "https://live.bilibili.com/5")
        self.assertEqual(by_id[5]["online"], 9)
        self.assertEqual(by_id[8]["area"], "娱乐")
        self.assertEqual(by_id[8]["live"], False)

    def test_search_article_and_bangumi(self):
        article = {"data": {"result": [{"id": 42, "title": "<em>专栏</em>", "author": "a",
                                        "desc": "d", "pub_time": 1793563792, "view": 7,
                                        "like": 3, "reply": 1, "category_name": "科技",
                                        "image_urls": ["i.jpg"]}]}}
        with mock.patch.object(A, "get_json", return_value=article):
            out = BilibiliAdapter(cookie="").search("专栏", search_type="article")
        it = out["items"][0]
        self.assertEqual(it["url"], "https://www.bilibili.com/read/cv42")
        self.assertEqual(it["cover"], "i.jpg")
        self.assertEqual(it["category"], "科技")

        bangumi = {"data": {"result": [{"season_id": 88, "media_id": 99, "title": "<em>番</em>",
                                        "cover": "c", "desc": "d", "pubtime": 1793563792,
                                        "season_type_name": "番剧", "goto_url": "g",
                                        "media_score": {"score": "9.1"},
                                        "ep_size": 12, "index_show": "全12话"}]}}
        with mock.patch.object(A, "get_json", return_value=bangumi):
            out = BilibiliAdapter(cookie="").search("番", search_type="bangumi")
        self.assertEqual(out["search_type"], "bangumi")
        it = out["items"][0]
        self.assertEqual((it["id"], it["title"]), (88, "番"))
        self.assertEqual(it["media_score"], "9.1")
        self.assertEqual(it["url"], "g")

        with mock.patch.object(A, "get_json", return_value=bangumi):
            out = BilibiliAdapter(cookie="").search("电影", search_type="movie")
        self.assertEqual(out["search_type"], "movie")

    def test_search_unknown_type_raises(self):
        with self.assertRaises(C.BiliError) as cm:
            BilibiliAdapter(cookie="").search("x", search_type="topic")
        self.assertEqual(cm.exception.kind, "api")


class VideoTest(unittest.TestCase):
    def test_video_normalizes(self):
        with mock.patch.object(A, "get_json", return_value={"data": VIEW}):
            out = BilibiliAdapter(cookie="").video("BV1xx411c7mD")
        self.assertEqual(out["id"], "BV1xx411c7mD")
        self.assertEqual(out["duration_hms"], "05:00")
        self.assertEqual(len(out["pages"]), 2)
        self.assertEqual(out["stats"]["view"], 11)
        self.assertEqual(out["author"], "UP主")

    def test_video_not_found(self):
        with mock.patch.object(A, "get_json", return_value={"data": None}):
            with self.assertRaises(C.BiliError) as cm:
                BilibiliAdapter(cookie="").video("BV1xx411c7mD")
        self.assertEqual(cm.exception.kind, "not_found")


class SubtitleTest(unittest.TestCase):
    def _adapter_with_view(self):
        ad = BilibiliAdapter(cookie="x")
        ad._view = lambda t: VIEW
        return ad

    def test_available_and_rate(self):
        # 400 字 / 100 秒（默认第一P 时长）= 4.0 字/秒 → 正常
        items = [{"from": 0.0, "to": 1.0, "text": "字" * 400}]
        ad = self._adapter_with_view()
        ad._subtitle_once = lambda bvid, cid: (items, "ai-zh")
        out = ad.subtitles("BV1xx411c7mD", max_chars=10)
        self.assertTrue(out["available"])
        self.assertEqual(out["lang"], "ai-zh")
        self.assertEqual(out["page_duration"], 100)     # 用第一P 时长，不是总 300
        self.assertEqual(out["rate"], 4.0)
        self.assertFalse(out["suspect"])
        self.assertTrue(out["truncated"])
        self.assertEqual(out["items"][0]["ts"], "00:00")

    def test_uses_selected_page_duration(self):
        items = [{"from": 0.0, "to": 1.0, "text": "字" * 400}]
        ad = self._adapter_with_view()
        ad._subtitle_once = lambda bvid, cid: (items, "ai-zh")
        out = ad.subtitles("BV1xx411c7mD", cid=789)     # 第二P 时长 200
        self.assertEqual(out["page_duration"], 200)
        self.assertEqual(out["rate"], 2.0)

    def test_suspect_when_rate_bad_and_inconsistent(self):
        # 10 字 / 100 秒 = 0.1 字/秒 → 异常；两次结果不同 → 判不可信
        a = [{"from": 0.0, "to": 1.0, "text": "短"}]
        b = [{"from": 0.0, "to": 1.0, "text": "完全不一样的内容"}]
        ad = self._adapter_with_view()
        ad._subtitle_once = mock.Mock(side_effect=[(a, "ai-zh"), (b, "ai-zh")])
        out = ad.subtitles("BV1xx411c7mD")
        self.assertTrue(out["suspect"])
        self.assertIn("不一致", out["suspect_reason"])

    def test_fallback_to_desc_and_comments(self):
        ad = self._adapter_with_view()
        ad._subtitle_once = lambda bvid, cid: (None, None)
        ad.comments = lambda t, limit=10, sort="hot": {"items": [{"user": "u", "content": "c"}]}
        out = ad.subtitles("BV1xx411c7mD")
        self.assertFalse(out["available"])
        self.assertEqual(out["fallback"]["type"], "desc+comments")
        self.assertEqual(out["fallback"]["desc"], "简介")
        self.assertEqual(len(out["fallback"]["comments"]), 1)


class CommentsTest(unittest.TestCase):
    def test_comments_normalizes(self):
        raw = {"data": {"replies": [
            {"member": {"uname": "甲"}, "like": 9, "content": {"message": "好看"}, "ctime": 1700000000},
        ]}}
        ad = BilibiliAdapter(cookie="x")
        ad._view = lambda t: VIEW
        with mock.patch.object(A, "get_json", return_value=raw):
            out = ad.comments("BV1xx411c7mD", limit=5)
        self.assertEqual(out["count"], 1)
        self.assertEqual(out["items"][0]["user"], "甲")
        self.assertEqual(out["items"][0]["like"], 9)
