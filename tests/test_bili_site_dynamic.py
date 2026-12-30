from tests.test_bili_site import DYN, Recorder, run
import unittest
from unittest import mock
from adapters.bilibili import client as C
from adapters.bilibili.capabilities import site as S


# ───────────────────────── 动态 ─────────────────────────

class DynamicTest(unittest.TestCase):
    def test_parses_archive_and_word(self):
        rec = Recorder(DYN)
        with mock.patch.object(C, "ensure_buvid", return_value="buvid3=1"), \
             mock.patch.object(C, "get_json", rec):
            out = run("dynamic", mid=2)
        url = rec.urls[0]
        self.assertIn("/x/polymer/web-dynamic/v1/feed/space?host_mid=2", url)
        self.assertIn("timezone_offset=-480", url)
        self.assertEqual(out["count"], 2)
        self.assertTrue(out["has_more"])
        self.assertEqual(out["offset"], "1163608706112290850")

        av = out["items"][0]
        self.assertEqual(av["kind"], "视频")
        self.assertEqual(av["title"], "视频标题")
        self.assertEqual(av["bvid"], "BV1x")
        self.assertEqual(av["url"], "https://www.bilibili.com/video/BV1x")
        self.assertEqual(av["time"], "2023-11-15 06:13")
        self.assertEqual(av["stats"], {"like": 10, "comment": 2, "forward": 1})

        word = out["items"][1]
        self.assertEqual(word["kind"], "动态")
        self.assertEqual(word["title"], "纯文字动态内容")   # 没标题就用正文首段
        self.assertEqual(word["url"], "https://t.bilibili.com/2")
        self.assertEqual(word["time"], "2024-01-01 12:00")  # 字符串时间原样截到分钟

    def test_limit(self):
        with mock.patch.object(C, "ensure_buvid", return_value=""), \
             mock.patch.object(C, "get_json", Recorder(DYN)):
            out = run("dynamic", mid=2, limit=1)
        self.assertEqual(out["count"], 1)

    def test_long_text_truncated_with_ellipsis(self):
        long_text = "很长的动态正文" * 30
        payload = {"code": 0, "data": {"items": [
            {"id_str": "9", "type": "DYNAMIC_TYPE_WORD",
             "modules": {"module_author": {"name": "UP", "mid": 2},
                         "module_dynamic": {"desc": {"text": long_text}}}}]}}
        with mock.patch.object(C, "ensure_buvid", return_value=""), \
             mock.patch.object(C, "get_json", Recorder(payload)):
            out = run("dynamic", mid=2)
        it = out["items"][0]
        self.assertEqual(len(it["title"]), 60)
        self.assertTrue(it["title"].endswith("…"))
        self.assertEqual(len(it["text"]), 140)
        self.assertTrue(it["text"].endswith("…"))

    def test_risk_maps_to_risk_kind(self):
        with mock.patch.object(C, "ensure_buvid", return_value=""), \
             mock.patch.object(C, "get_json",
                               side_effect=C.BiliError("x", code=-352)):
            with self.assertRaises(C.BiliError) as cm:
                run("dynamic", mid=2)
        self.assertEqual(cm.exception.kind, "risk")
        self.assertEqual(cm.exception.code, -352)

    def test_other_error_passthrough(self):
        with mock.patch.object(C, "ensure_buvid", return_value=""), \
             mock.patch.object(C, "get_json",
                               side_effect=C.BiliError("x", code=-404, kind="not_found")):
            with self.assertRaises(C.BiliError) as cm:
                run("dynamic", mid=2)
        self.assertEqual(cm.exception.kind, "not_found")
