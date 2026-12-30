from tests.test_bili_site import Recorder, run
import unittest
from unittest import mock
from adapters.bilibili import client as C
from adapters.bilibili.capabilities import site as S


# ───────────────────────── UP主 ─────────────────────────

class UpInfoTest(unittest.TestCase):
    PAYLOAD = {"code": 0, "data": {"mid": 2, "name": "碧诗", "sex": "男", "sign": "签名",
                                   "level": 6, "rank": 20000, "face": "f.jpg", "jointime": 0}}

    def test_fields(self):
        rec = Recorder(self.PAYLOAD)
        with mock.patch.object(C, "ensure_buvid", return_value="buvid3=1"), \
             mock.patch.object(C, "wbi_get", rec):
            out = run("up_info", mid=2)
        self.assertIn("/x/space/wbi/acc/info", rec.urls[0])
        self.assertEqual(rec.params[0]["mid"], 2)
        self.assertEqual(out["name"], "碧诗")
        self.assertEqual(out["level"], 6)
        self.assertIsNone(out["jointime"])              # 0 不渲染成 1970
        self.assertEqual(out["url"], "https://space.bilibili.com/2")
        self.assertEqual(out["platform"], "bilibili")

    def test_uses_buvid_and_retries_with_fingerprint_on_risk(self):
        calls = []

        def fake(url, params, cookie="", **kw):
            calls.append(dict(params))
            if len(calls) == 1:
                raise C.BiliError("接口错误 code=-352", code=-352)
            return self.PAYLOAD

        with mock.patch.object(C, "ensure_buvid", return_value="buvid3=1") as buv, \
             mock.patch.object(C, "wbi_get", side_effect=fake):
            out = run("up_info", mid=2)
        buv.assert_called_once()                         # 没 buvid3 时补一个指纹
        self.assertEqual(len(calls), 2)                  # 先最小参数，再补 dm_* 重试
        self.assertEqual(calls[0], {"mid": 2})
        self.assertIn("dm_img_list", calls[1])
        self.assertEqual(calls[1]["mid"], 2)
        self.assertEqual(out["name"], "碧诗")

    def test_retries_once_when_account_not_logged_in(self):
        calls = []

        def fake(url, params, cookie="", **kw):
            calls.append(dict(params))
            if len(calls) == 1:
                raise C.BiliError("账号未登录", code=-101, kind="auth")
            return self.PAYLOAD

        with mock.patch.object(C, "ensure_buvid", return_value=""), \
             mock.patch.object(C, "wbi_get", side_effect=fake):
            out = run("up_info", mid=2)
        self.assertEqual(len(calls), 2)
        self.assertIn("dm_cover_img_str", calls[1])
        self.assertEqual(out["name"], "碧诗")

    def test_other_error_not_retried(self):
        calls = []

        def fake(url, params, cookie="", **kw):
            calls.append(url)
            raise C.BiliError("不存在", code=-404, kind="not_found")

        with mock.patch.object(C, "ensure_buvid", return_value=""), \
             mock.patch.object(C, "wbi_get", side_effect=fake):
            with self.assertRaises(C.BiliError):
                run("up_info", mid=2)
        self.assertEqual(len(calls), 1)

    def test_empty_data_raises_not_found(self):
        with mock.patch.object(C, "ensure_buvid", return_value=""), \
             mock.patch.object(C, "wbi_get", Recorder({"code": 0, "data": None})):
            with self.assertRaises(C.BiliError) as cm:
                run("up_info", mid=2)
        self.assertEqual(cm.exception.kind, "not_found")


class UpVideosTest(unittest.TestCase):
    VLIST = [{"bvid": "BV1x", "aid": 5, "title": "投稿1", "author": "碧诗",
              "created": 1700000000, "length": "03:20", "play": 10,
              "video_review": 1, "comment": 2, "description": "d", "pic": "p.jpg"}]

    def test_reads_vlist_inside_list_object(self):
        payload = {"code": 0, "data": {"list": {"slist": [], "tlist": [], "vlist": self.VLIST},
                                       "page": {"count": 42, "pn": 1, "ps": 20}}}
        rec = Recorder(payload)
        with mock.patch.object(C, "ensure_buvid", return_value=""), \
             mock.patch.object(C, "wbi_get", rec):
            out = run("up_videos", mid=2, page_size=20)
        self.assertIn("/x/space/wbi/arc/search", rec.urls[0])
        self.assertEqual(out["count"], 1)
        self.assertEqual(out["total"], 42)
        self.assertEqual(out["author"], "碧诗")
        it = out["items"][0]
        self.assertEqual(it["duration"], "03:20")
        self.assertEqual(it["pubdate"], "2023-11-15 06:13")
        self.assertEqual(it["url"], "https://www.bilibili.com/video/BV1x")

    def test_tolerates_plain_list(self):
        payload = {"code": 0, "data": {"list": self.VLIST, "page": {"count": 1}}}
        with mock.patch.object(C, "ensure_buvid", return_value=""), \
             mock.patch.object(C, "wbi_get", Recorder(payload)):
            out = run("up_videos", mid=2)
        self.assertEqual(out["count"], 1)
        self.assertEqual(out["total"], 1)

    def test_empty_data_raises(self):
        with mock.patch.object(C, "ensure_buvid", return_value=""), \
             mock.patch.object(C, "wbi_get", Recorder({"code": 0, "data": {}})):
            with self.assertRaises(C.BiliError) as cm:
                run("up_videos", mid=2)
        self.assertEqual(cm.exception.kind, "not_found")
