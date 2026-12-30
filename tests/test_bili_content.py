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
