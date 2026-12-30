from tests.test_bili_content import FakeAdapter, SAMPLE_BV, router
import json
import unittest
import urllib.error
import zlib
from unittest import mock
from adapters.bilibili import client as C
from adapters.bilibili.capabilities import CAPABILITIES as REG
from adapters.bilibili.capabilities import catalog, content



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
