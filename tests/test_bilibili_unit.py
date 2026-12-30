"""B站适配器单元测试 —— 全部离线（mock 掉网络层），零第三方依赖。

运行：
    python -m unittest discover -s tests -t .        # 标准库
    pytest -q                                        # 若装了 pytest（可直接跑本文件）
"""
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from adapters.bilibili import adapter as A
from adapters.bilibili import client as C
from adapters.bilibili.adapter import BilibiliAdapter, _bj_time, _clean, _ts

# ───────────────────────── 测试数据 ─────────────────────────

VIEW = {
    "bvid": "BV1xx411c7mD", "aid": 123, "cid": 456,
    "title": "测试视频", "desc": "简介", "owner": {"name": "UP主"},
    "duration": 300, "pubdate": 1700000000, "pic": "http://i0.hdslb.com/x.jpg",
    "pages": [{"cid": 456, "part": "P1", "duration": 100},
              {"cid": 789, "part": "P2", "duration": 200}],
    "stat": {"view": 11, "danmaku": 22, "reply": 33, "favorite": 44,
             "coin": 55, "share": 66, "like": 77},
}


class _Resp:
    """伪造成 urlopen 的上下文管理器。"""

    def __init__(self, payload):
        self._payload = payload

    def read(self):
        return json.dumps(self._payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


# ───────────────────────── 工具函数 ─────────────────────────

class UtilsTest(unittest.TestCase):
    def test_clean_strips_html(self):
        self.assertEqual(_clean('<em class="keyword">爱莉</em>希雅'), "爱莉希雅")
        self.assertEqual(_clean(None), "")

    def test_ts(self):
        self.assertEqual(_ts(0), "00:00")
        self.assertEqual(_ts(75), "01:15")
        self.assertEqual(_ts(3601), "60:01")

    def test_bj_time_is_timezone_independent(self):
        # 1700000000 = 2023-11-14 22:13:20 UTC = 2023-11-15 06:13:20 北京时间
        self.assertEqual(_bj_time(1700000000), "2023-11-15 06:13")
        self.assertEqual(_bj_time(1700000000, "%Y-%m-%d"), "2023-11-15")
        self.assertEqual(_bj_time(0), "1970-01-01 08:00")
        self.assertEqual(_bj_time(None), "1970-01-01 08:00")


# ───────────────────────── BV / wbi ─────────────────────────

class BvidTest(unittest.TestCase):
    def test_parse_from_url_and_bare(self):
        self.assertEqual(C.parse_bvid("https://www.bilibili.com/video/BV1tXx56WECd/?p=1"),
                         "BV1tXx56WECd")
        self.assertEqual(C.parse_bvid("BV1tXx56WECd"), "BV1tXx56WECd")

    def test_parse_invalid(self):
        with self.assertRaises(C.BiliError) as cm:
            C.parse_bvid("这不是BV号")
        self.assertEqual(cm.exception.kind, "not_found")


class WbiTest(unittest.TestCase):
    # B站官方文档里的示例 img_key/sub_key
    IMG = "7cd084941338484aae1ad9425b84077c"
    SUB = "4932caff0ff746eab6f01bf08b70ac45"

    def test_mixin_key_known_vector(self):
        self.assertEqual(C.mixin_key(self.IMG, self.SUB),
                         "ea1db124af3c7062474693fa704f4ff8")

    def test_mixin_key_empty_raises(self):
        with self.assertRaises(C.BiliError):
            C.mixin_key("", self.SUB)

    def test_wbi_query_has_signature(self):
        q = C.wbi_query({"keyword": "x", "page": 1}, "MIXKEY")
        self.assertIn("wts=", q)
        self.assertIn("w_rid=", q)
        # w_rid == md5(除 w_rid 外的 query + mix)
        base, rid = q.rsplit("&w_rid=", 1)
        import hashlib
        self.assertEqual(rid, hashlib.md5((base + "MIXKEY").encode()).hexdigest())


# ───────────────────────── 请求层（错误归一化） ─────────────────────────

class ClientTest(unittest.TestCase):
    def test_ok_passthrough(self):
        with mock.patch.object(C.urllib.request, "urlopen", return_value=_Resp({"code": 0, "data": {"x": 1}})):
            self.assertEqual(C.get_json("http://x", "", tries=1), {"code": 0, "data": {"x": 1}})

    def test_bare_json_without_code(self):
        # 字幕 CDN 直接返回裸 JSON，没有 code 字段
        with mock.patch.object(C.urllib.request, "urlopen", return_value=_Resp({"body": [1, 2]})):
            self.assertEqual(C.get_json("http://x", "", tries=1), {"body": [1, 2]})

    def test_risk_412_immediate(self):
        with mock.patch.object(C.urllib.request, "urlopen", return_value=_Resp({"code": -412, "message": "风控"})):
            with self.assertRaises(C.BiliError) as cm:
                C.get_json("http://x", "", tries=3)
        self.assertEqual(cm.exception.kind, "risk")

    def test_business_error_no_retry(self):
        calls = {"n": 0}

        def fake(*a, **k):
            calls["n"] += 1
            return _Resp({"code": -999, "message": "boom"})

        with mock.patch.object(C.urllib.request, "urlopen", side_effect=fake):
            with self.assertRaises(C.BiliError):
                C.get_json("http://x", "", tries=3)
        self.assertEqual(calls["n"], 1)  # 业务错误不重试
