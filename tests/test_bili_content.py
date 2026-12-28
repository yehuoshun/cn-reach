# -*- coding: utf-8 -*-
"""content 能力层单测 —— 全部离线（mock 掉网络层），零第三方依赖。

运行：
    PYTHONPATH=. PYTHONUTF8=1 python -m unittest discover -s tests -t .

约定：
  - 只 patch client.get_json / client.wbi_get / content._get_bytes，不碰真网络；
  - 弹幕 protobuf 的样例字节按实测字段号手工编码（见 adapters/bilibili/pb.py）；
  - 每个能力都要验证「返回体带 platform」和「参数透传」。
"""
import json
import unittest
import urllib.error
import zlib
from unittest import mock

from adapters.bilibili import client as C
from adapters.bilibili.capabilities import CAPABILITIES as REG
from adapters.bilibili.capabilities import catalog, content
from adapters.bilibili.capabilities.spec import Capability

SAMPLE_BV = "BV1xx411c7mD"

# adapter.video 归一化之后的形状（能力层拿到的就是它）
VIEW = {
    "platform": "bilibili", "id": SAMPLE_BV, "aid": 123, "cid": 456,
    "title": "测试视频", "duration": 300,
    "pages": [{"cid": 456, "part": "P1", "duration": 100},
              {"cid": 789, "part": "P2", "duration": 200}],
}

EXPECTED_NAMES = {"search", "video", "subtitle", "comments", "pages",
                  "replies", "related", "hot_search", "suggest", "tags",
                  "collections", "collection_items", "notes", "note",
                  "note_forbid"}
# 需要登录态的能力（其余都是匿名公开能力）
AUTH_CAPS = set()
# 主参数名（用于契约检查；无主参数的能力不在此表）
PRIMARY_PARAM = {
    "search": "keyword", "video": "target", "subtitle": "target",
    "comments": "target", "pages": "target",
    "replies": "target", "related": "target",
    "suggest": "keyword", "tags": "target",
    "collections": "mid", "collection_items": "mid",
    "notes": "target", "note": "cvid", "note_forbid": "target",
}


# ───────────────────────── 测试替身 ─────────────────────────


class FakeAdapter:
    """替身：不碰网络，只记录被调用的参数。"""

    name = "bilibili"

    def __init__(self, view=None, cookie=""):
        self.cookie = cookie
        self._view = dict(view or VIEW)
        self.calls = []

    def video(self, target):
        self.calls.append(("video", target))
        return dict(self._view)

    def search(self, keyword, page=1, page_size=20, order="totalrank", limit=None,
               search_type="video"):
        self.calls.append(("search", keyword, page, page_size, order, limit, search_type))
        return {"query": keyword, "count": 0, "items": []}      # 故意不带 platform

    def subtitles(self, target, cid=None, max_chars=None):
        self.calls.append(("subtitles", target, cid, max_chars))
        return {"id": SAMPLE_BV, "available": False}

    def comments(self, target, limit=20, sort="hot"):
        self.calls.append(("comments", target, limit, sort))
        return {"count": 0, "items": []}


def router(table):
    """按 URL 子串分派 client.get_json；未登记的 URL 直接断言失败（防止漏 patch 真联网）。"""
    calls = []

    def _get_json(url, cookie="", **kw):
        calls.append((url, cookie))
        for mark, payload in table:
            if mark in url:
                if isinstance(payload, Exception):
                    raise payload
                if callable(payload):
                    return payload(url)
                return payload
        raise AssertionError(f"未预期的请求：{url}")

    _get_json.calls = calls
    return _get_json


# ───────────────────────── protobuf 样例（字段号照实测） ─────────────────────────


def _varint(n: int) -> bytes:
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        out.append((b | 0x80) if n else b)
        if not n:
            return bytes(out)


def _vfield(no: int, val: int) -> bytes:
    return _varint(no << 3) + _varint(val)


def _bfield(no: int, val) -> bytes:
    if isinstance(val, str):
        val = val.encode("utf-8")
    return _varint((no << 3) | 2) + _varint(len(val)) + val


def _elem(progress=1000, mode=1, color=16777215, text="弹幕", ctime=1793503176,
          mid_hash="259af544", action=None, dmid=2234825639763770880) -> bytes:
    body = (_vfield(1, dmid) + _vfield(2, progress) + _vfield(3, mode)
            + _vfield(4, 25) + _vfield(5, color) + _bfield(6, mid_hash)
            + _bfield(7, text) + _vfield(8, ctime) + _vfield(9, 10)
            + _bfield(12, str(dmid)))
    if action:
        body += _bfield(22, action)
    return body


def _seg(*elems) -> bytes:
    return b"".join(_bfield(1, e) for e in elems)


DM_XML = ('<?xml version="1.0" encoding="UTF-8"?><i><chatserver>chat.bilibili.com</chatserver>'
          '<d p="1.5,1,25,16777215,1793503176,0,259af544,2234825639763770881">第一条</d>'
          '<d p="2.5,5,18,255,1793503180,0,deadbeef,2234825639763770882">顶部第二条</d></i>')


# ───────────────────────── 契约 ─────────────────────────


class ContractTest(unittest.TestCase):
    def test_fifteen_capabilities_declared(self):
        names = [c.name for c in content.CAPABILITIES]
        self.assertEqual(set(names), EXPECTED_NAMES)
        self.assertEqual(len(names), 15, "能力名不能重复")

    def test_every_capability_is_well_formed(self):
        for cap in content.CAPABILITIES:
            self.assertIsInstance(cap, Capability)
            self.assertEqual(cap.auth, cap.name in AUTH_CAPS,
                             f"{cap.name} 的登录态标记不对")
            self.assertFalse(cap.mutating, "只读项目不允许写能力")
            self.assertTrue(cap.summary, f"{cap.name} 缺中文说明")
            self.assertTrue(callable(cap.handler))
            pnames = [p.name for p in cap.params]
            self.assertEqual(len(pnames), len(set(pnames)), f"{cap.name} 参数重名")
            want = PRIMARY_PARAM.get(cap.name)
            if want:
                self.assertIn(want, pnames, f"{cap.name} 缺主参数 {want}")

    def test_registered_in_registry(self):
        for cap in content.CAPABILITIES:
            self.assertIs(REG[cap.name], cap)

    def test_catalog_has_no_endpoint_details(self):
        blob = json.dumps(catalog(), ensure_ascii=False)
        self.assertNotIn("http", blob)
        self.assertNotIn("api.bilibili.com", blob)
        for row in catalog():
            self.assertEqual(set(row), {"name", "summary", "auth", "params"})

    def test_missing_required_param_raises(self):
        cap = REG["search"]
        with self.assertRaises(ValueError):
            cap.run(FakeAdapter())

    def test_unknown_param_raises(self):
        with self.assertRaises(ValueError):
            REG["video"].bind(target="x", nope=1)

    def test_handlers_never_load_cookie_again(self):
        # 统一口径：cookie 取 ad.cookie，handler 里不许再 load_cookie
        fake = FakeAdapter(cookie="SESSDATA=inject")
        with mock.patch.object(C, "load_cookie", side_effect=AssertionError("不该 load_cookie")), \
             mock.patch.object(C, "wbi_mix_cached", return_value="MIX"), \
             mock.patch.object(C, "get_json", router([
                 ("/x/web-interface/archive/related", {"data": []}),
             ])):
            content._pages(fake, SAMPLE_BV)
            content._search(fake, "关键词")


# ───────────────────────── 包装 adapter 的 4 个能力 ─────────────────────────


class WrapperTest(unittest.TestCase):
    def test_search_passes_params_and_adds_platform(self):
        fake = FakeAdapter()
        out = content._search(fake, "爱莉希雅", page=2, page_size=5,
                             order="pubdate", limit=3)
        self.assertEqual(fake.calls[-1],
                         ("search", "爱莉希雅", 2, 5, "pubdate", 3, "video"))
        self.assertEqual(out["platform"], "bilibili")     # 适配器没给，能力层补上
        content._search(fake, "原神", search_type="user")
        self.assertEqual(fake.calls[-1][-1], "user")

    def test_video_passthrough(self):
        fake = FakeAdapter()
        out = content._video(fake, SAMPLE_BV)
        self.assertEqual(fake.calls[-1], ("video", SAMPLE_BV))
        self.assertEqual(out["id"], SAMPLE_BV)
        self.assertEqual(out["platform"], "bilibili")

    def test_subtitle_passthrough(self):
        fake = FakeAdapter()
        out = content._subtitle(fake, SAMPLE_BV, cid=789, max_chars=120)
        self.assertEqual(fake.calls[-1], ("subtitles", SAMPLE_BV, 789, 120))
        self.assertEqual(out["platform"], "bilibili")

    def test_comments_passthrough(self):
        fake = FakeAdapter()
        out = content._comments(fake, SAMPLE_BV, limit=7, sort="time")
        self.assertEqual(fake.calls[-1], ("comments", SAMPLE_BV, 7, "time"))
        self.assertEqual(out["platform"], "bilibili")


# ───────────────────────── 分P ─────────────────────────


class PagesTest(unittest.TestCase):
    def test_pages_normalized(self):
        fake = FakeAdapter()
        out = content._pages(fake, SAMPLE_BV)
        self.assertEqual(out["count"], 2)
        self.assertEqual(out["current"], 456)
        p2 = out["items"][1]
        self.assertEqual((p2["index"], p2["cid"], p2["part"]), (2, 789, "P2"))
        self.assertEqual(p2["duration_hms"], "03:20")
        self.assertEqual(out["platform"], "bilibili")

    def test_pages_fallback_when_missing(self):
        view = dict(VIEW)
        view.pop("pages")
        out = content._pages(FakeAdapter(view=view), SAMPLE_BV)
        self.assertEqual(out["count"], 1)
        self.assertEqual(out["items"][0]["cid"], 456)
        self.assertEqual(out["items"][0]["part"], "测试视频")


# ───────────────────────── 播放地址 ─────────────────────────


PLAY_DATA = {
    "quality": 64,
    "accept_quality": [112, 80, 64],
    "accept_description": ["高清 1080P+", "高清 1080P", "清晰 480P"],
    "dash": {
        "duration": 300,
        "video": [
            {"id": 80, "height": 1080, "width": 1920, "bandwidth": 1_000_000,
             "codecid": 7, "codecs": "avc1.640032", "baseUrl": "https://cdn/v-avc-low.m4s"},
            {"id": 80, "height": 1080, "width": 1920, "bandwidth": 3_000_000,
             "codecid": 7, "codecs": "avc1.640032", "baseUrl": "https://cdn/v-avc-high.m4s"},
            {"id": 64, "height": 480, "width": 854, "bandwidth": 500_000,
             "codecid": 12, "codecs": "hev1.1.6", "base_url": "https://cdn/v-hevc.m4s"},
            {"id": 32, "height": 360, "width": 640, "bandwidth": 200_000,
             "codecid": 7, "codecs": "avc1.4d401e", "baseUrl": "https://cdn/v-360.m4s"},
        ],
        "audio": [
            {"id": 30280, "bandwidth": 192_000, "codecs": "mp4a.40.2",
             "baseUrl": "https://cdn/a-192.m4s"},
            {"id": 30216, "bandwidth": 64_000, "codecs": "mp4a.40.2",
             "baseUrl": "https://cdn/a-64.m4s"},
        ],
    },
    "durl": [],
}


# ───────────────────────── 子评论 ─────────────────────────


def _reply(rpid, user="甲", like=1, rcount=0, ctime=1793503176, parent=0):
    return {"rpid": rpid, "mid": 42, "like": like, "rcount": rcount, "ctime": ctime,
            "parent": parent, "root": 999,
            "member": {"uname": user}, "content": {"message": f"回复{rpid}"}}


class RepliesTest(unittest.TestCase):
    def test_sub_replies_with_explicit_root(self):
        gj = router([("/x/v2/reply/reply", {"data": {
            "replies": [_reply(2, "乙", parent=322153888384), _reply(3, "丙")],
            "page": {"num": 1, "size": 20, "count": 2}}})])
        with mock.patch.object(C, "get_json", gj):
            out = content._replies(FakeAdapter(), SAMPLE_BV, root=322153888384, limit=10)
        self.assertEqual(out["root"], 322153888384)
        self.assertEqual(out["count"], 2)
        self.assertEqual(out["items"][0]["user"], "乙")
        self.assertEqual(out["items"][0]["parent"], 322153888384)
        self.assertEqual(out["items"][0]["content"], "回复2")
        self.assertIn("root=322153888384", gj.calls[0][0])
        self.assertIn("pn=1", gj.calls[0][0])
        self.assertNotIn("root_comment", out)

    def test_picks_hot_root_when_root_missing(self):
        gj = router([
            ("/x/v2/reply/reply", {"data": {"replies": [_reply(7)], "page": {"count": 1}}}),
            ("/x/v2/reply?", {"data": {"replies": [_reply(5, "无回复", rcount=0),
                                                    _reply(9, "有回复", rcount=3)]}}),
        ])
        with mock.patch.object(C, "get_json", gj):
            out = content._replies(FakeAdapter(), SAMPLE_BV)
        self.assertEqual(out["root"], 9, "应挑有回复的那条主评论")
        self.assertEqual(out["root_comment"]["user"], "有回复")
        self.assertEqual(out["count"], 1)

    def test_empty_comment_area_raises(self):
        gj = router([("/x/v2/reply?", {"data": {"replies": []}})])
        with mock.patch.object(C, "get_json", gj):
            with self.assertRaises(C.BiliError) as cm:
                content._replies(FakeAdapter(), SAMPLE_BV)
        self.assertEqual(cm.exception.kind, "not_found")

    def test_limit_truncates_without_extra_page(self):
        batch = [_reply(i) for i in range(1, 6)]
        gj = router([("/x/v2/reply/reply",
                      {"data": {"replies": batch, "page": {"count": 5}}})])
        with mock.patch.object(C, "get_json", gj):
            out = content._replies(FakeAdapter(), SAMPLE_BV, root=999, limit=2)
        self.assertEqual(out["count"], 2)
        self.assertEqual(len(gj.calls), 1)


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


# ───────────────────────── 视频公开笔记 ─────────────────────────

NOTES_DATA = {"code": 0, "data": {
    "list": [{"cvid": 15160286, "title": "笔记标题", "summary": "笔记摘要",
              "pubtime": 1700000000, "web_url": "https://www.bilibili.com/opus/1",
              "author": {"mid": 2, "name": "UP甲"}, "likes": 12, "has_like": False}],
    "page": {"total": 1, "size": 20, "num": 1},
    "show_public_note": True, "message": "",
}}


class NoteListTest(unittest.TestCase):
    def test_notes_list(self):
        r = router([("/x/note/publish/list/archive", NOTES_DATA)])
        with mock.patch.object(C, "get_json", r):
            out = content._notes(FakeAdapter(), SAMPLE_BV, page=2, page_size=5)
        self.assertEqual(out["platform"], "bilibili")
        self.assertEqual(out["aid"], 123)
        self.assertEqual(out["total"], 1)
        self.assertEqual(out["count"], 1)
        self.assertIn("oid=123", r.calls[-1][0])
        self.assertIn("pn=2", r.calls[-1][0])
        self.assertIn("ps=5", r.calls[-1][0])
        it = out["items"][0]
        self.assertEqual(it["cvid"], 15160286)
        self.assertEqual(it["title"], "笔记标题")
        self.assertEqual(it["author"], "UP甲")
        self.assertEqual(it["published"], "2023-11-15 06:13")
        self.assertEqual(it["url"], "https://www.bilibili.com/opus/1")

    def test_notes_empty(self):
        r = router([("/x/note/publish/list/archive", {"code": 0, "data": {"list": []}})])
        with mock.patch.object(C, "get_json", r):
            out = content._notes(FakeAdapter(), SAMPLE_BV)
        self.assertEqual(out["count"], 0)
        self.assertEqual(out["items"], [])


class NoteTest(unittest.TestCase):
    def test_note_parses_quill(self):
        payload = {"code": 0, "data": {
            "cvid": 15160286, "note_id": 99, "title": "笔记标题", "summary": "摘要",
            "content": json.dumps([{"insert": "第一段"}, {"insert": "\n"},
                                   {"insert": "第二段"}]),
            "tags": [{"id": 1}], "forbid_note_entrance": False,
            "arc": {"oid": 338677252, "title": "视频"},
            "author": {"mid": 2, "name": "UP甲"},
        }}
        r = router([("/x/note/publish/info", payload)])
        with mock.patch.object(C, "get_json", r):
            out = content._note(FakeAdapter(), "cv15160286")
        self.assertEqual(out["cvid"], 15160286)
        self.assertEqual(out["title"], "笔记标题")
        self.assertEqual(out["aid"], 338677252)
        self.assertEqual(out["text"], "第一段\n第二段")
        self.assertIn("cvid=15160286", r.calls[-1][0])

    def test_invalid_cvid_raises_without_request(self):
        with mock.patch.object(C, "get_json") as gj:
            with self.assertRaises(C.BiliError) as cm:
                content._note(FakeAdapter(), "abc")
        self.assertEqual(cm.exception.kind, "not_found")
        gj.assert_not_called()

    def test_empty_raises(self):
        r = router([("/x/note/publish/info", {"code": 0, "data": {}})])
        with mock.patch.object(C, "get_json", r):
            with self.assertRaises(C.BiliError) as cm:
                content._note(FakeAdapter(), "123")
        self.assertEqual(cm.exception.kind, "not_found")


class NoteForbidTest(unittest.TestCase):
    def test_note_forbid(self):
        r = router([("/x/note/is_forbid", {"code": 0, "data": {"forbid_note_entrance": True}})])
        with mock.patch.object(C, "get_json", r):
            out = content._note_forbid(FakeAdapter(), SAMPLE_BV)
        self.assertTrue(out["forbid_note_entrance"])
        self.assertEqual(out["aid"], 123)
        self.assertIn("aid=123", r.calls[-1][0])


if __name__ == "__main__":
    unittest.main()
