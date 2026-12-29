# -*- coding: utf-8 -*-
"""小黑盒离线单元测试：hkey 签名 / 请求层错误归一化 / 节流 / 归一化函数。"""
from __future__ import annotations

import unittest
import urllib.error
import urllib.parse
from unittest import mock

from adapters.heybox import client, normalize, signing


class SigningTest(unittest.TestCase):
    def test_hkey_known_vectors(self):
        self.assertEqual(signing._tr("/bbs/app/feeds", 1700000000, "TESTNONCE"), "Y1T7I06")
        self.assertEqual(signing._tr("/game/get_game_detail/", 1735600000, "ABC123"), "UP13S08")
        self.assertEqual(
            signing._tr("/bbs/app/api/general/search/v1", 1700000123, "0123456789ABCDEF"),
            "YT27P47")

    def test_make_sign_params_deterministic(self):
        with mock.patch.object(signing.time, "time", return_value=1700000000.0), \
             mock.patch.object(signing.random, "random", return_value=0.5):
            p = signing.make_sign_params("/bbs/app/feeds")
        self.assertEqual(p, {
            "version": "999.0.4",
            "hkey": "XSPVT75",
            "_time": "1700000000",
            "nonce": "C9C2205A64A998792816AC0C386BE78E",
        })

    def test_make_sign_params_keys(self):
        p = signing.make_sign_params("/bbs/app/feeds")
        self.assertEqual(set(p), {"version", "hkey", "_time", "nonce"})
        self.assertEqual(p["version"], "999.0.4")


class UnwrapTest(unittest.TestCase):
    def test_ok(self):
        self.assertEqual(client._unwrap({"status": "ok", "result": {"a": 1}}), {"a": 1})

    def test_ok_null_result(self):
        self.assertEqual(client._unwrap({"status": "ok", "result": None}), {})

    def test_no_status_passthrough(self):
        payload = {"a": 1}
        self.assertEqual(client._unwrap(payload), payload)

    def test_show_captcha_is_risk(self):
        with self.assertRaises(client.HeyBoxError) as ctx:
            client._unwrap({"status": "show_captcha", "msg": ""})
        self.assertEqual(ctx.exception.kind, "risk")

    def test_login_variants_are_auth(self):
        for st in ("login", "relogin", "expired"):
            with self.subTest(status=st), self.assertRaises(client.HeyBoxError) as ctx:
                client._unwrap({"status": st, "msg": "请登录"})
            self.assertEqual(ctx.exception.kind, "auth")

    def test_failed_and_unknown_are_api(self):
        for st in ("failed", "something_new"):
            with self.subTest(status=st), self.assertRaises(client.HeyBoxError) as ctx:
                client._unwrap({"status": st, "msg": "x"})
            self.assertEqual(ctx.exception.kind, "api")


class MakeUrlTest(unittest.TestCase):
    def test_url_has_base_params_and_signature(self):
        url = client.make_url("/bbs/app/feeds", {"offset": 20, "skip": None})
        self.assertTrue(url.startswith(client.API + "/bbs/app/feeds?"))
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query, keep_blank_values=True)
        flat = {k: v[0] for k, v in q.items()}
        for k, v in client.BASE_PARAMS.items():
            self.assertEqual(flat[k], v)
        self.assertEqual(flat["version"], "999.0.4")
        self.assertEqual(flat["offset"], "20")
        self.assertNotIn("skip", flat)
        for k in ("hkey", "_time", "nonce"):
            self.assertTrue(flat[k])
        for k in ("heybox_id", "_rnd", "cookie", "token", "pkey", "x_xhh_tokenid"):
            self.assertNotIn(k, flat)

    def test_path_without_leading_slash(self):
        self.assertIn("?os_type=web", client.make_url("bbs/app/feeds"))


class _Resp:
    def __init__(self, payload: bytes):
        self._payload = payload

    def read(self):
        return self._payload

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class RequestTest(unittest.TestCase):
    def test_http_404_no_retry_not_found(self):
        err = urllib.error.HTTPError("http://x", 404, "Not Found", {}, None)
        with mock.patch.object(client.urllib.request, "urlopen", side_effect=err) as m, \
             mock.patch.object(client.time, "sleep") as sleep:
            with self.assertRaises(client.HeyBoxError) as ctx:
                client._request("http://x")
        self.assertEqual(ctx.exception.kind, "not_found")
        self.assertEqual(m.call_count, 1)
        sleep.assert_not_called()

    def test_http_500_retries_then_succeeds(self):
        err = urllib.error.HTTPError("http://x", 500, "Server Error", {}, None)
        with mock.patch.object(
                client.urllib.request, "urlopen",
                side_effect=[err, _Resp(b'{"status":"ok","result":{"a":1}}')]) as m, \
             mock.patch.object(client.time, "sleep") as sleep:
            out = client._request("http://x")
        self.assertEqual(out, {"status": "ok", "result": {"a": 1}})
        self.assertEqual(m.call_count, 2)
        sleep.assert_called_once()

    def test_network_error_retries_then_raises_network(self):
        with mock.patch.object(client.urllib.request, "urlopen",
                               side_effect=OSError("boom")) as m, \
             mock.patch.object(client.time, "sleep"):
            with self.assertRaises(client.HeyBoxError) as ctx:
                client._request("http://x", tries=2)
        self.assertEqual(ctx.exception.kind, "network")
        self.assertEqual(m.call_count, 2)

    def test_non_json_and_empty_are_api(self):
        with mock.patch.object(client.urllib.request, "urlopen",
                               return_value=_Resp(b"not json")):
            with self.assertRaises(client.HeyBoxError) as ctx:
                client._request("http://x")
        self.assertEqual(ctx.exception.kind, "api")
        with mock.patch.object(client.urllib.request, "urlopen", return_value=_Resp(b"  ")):
            with self.assertRaises(client.HeyBoxError) as ctx:
                client._request("http://x")
        self.assertEqual(ctx.exception.kind, "api")


class ThrottleTest(unittest.TestCase):
    def setUp(self):
        client._last_request = 0.0

    def test_throttle_waits_when_too_soon(self):
        client._last_request = 100.0
        with mock.patch.object(client.time, "monotonic", side_effect=[100.2, 100.8]), \
             mock.patch.object(client.time, "sleep") as sleep:
            client._throttle(0.8)
        sleep.assert_called_once()
        self.assertAlmostEqual(sleep.call_args[0][0], 0.6, places=6)

    def test_throttle_no_wait_when_enough_time(self):
        client._last_request = 100.0
        with mock.patch.object(client.time, "monotonic", side_effect=[101.0, 101.0]), \
             mock.patch.object(client.time, "sleep") as sleep:
            client._throttle(0.8)
        sleep.assert_not_called()


class GetResultTest(unittest.TestCase):
    def test_get_result_uses_throttle_and_unwrap(self):
        with mock.patch.object(client, "_throttle") as th, \
             mock.patch.object(client, "make_url", return_value="http://fake") as mk, \
             mock.patch.object(client, "_request",
                               return_value={"status": "ok", "result": {"x": 1}}) as rq:
            out = client.get_result("/bbs/app/feeds", {"offset": 0})
        self.assertEqual(out, {"x": 1})
        th.assert_called_once_with()
        mk.assert_called_once_with("/bbs/app/feeds", {"offset": 0})
        rq.assert_called_once_with("http://fake", timeout=15, tries=3)


class NormalizeTest(unittest.TestCase):
    def test_clean_and_bj_time(self):
        self.assertEqual(normalize.clean("<p>你好 &amp; 世界</p>"), "你好 & 世界")
        self.assertEqual(normalize.clean(None), "")
        self.assertEqual(normalize.bj_time(1700000000), "2023-11-15 06:13")
        self.assertEqual(normalize.bj_time("1700000000", "%Y-%m-%d"), "2023-11-15")
        self.assertIsNone(normalize.bj_time(0))
        self.assertIsNone(normalize.bj_time("abc"))
        self.assertIsNone(normalize.bj_time(None))

    def test_post_item_shape(self):
        link = {
            "linkid": 123, "title": "<b>标题</b>", "description": "正文",
            "user": {"userid": "99", "username": "盒友", "avatar": "a.png",
                     "level_info": {"level": 5}},
            "topics": [{"topic_id": 1, "name": "原神"}, {"topic_id": 2, "name": ""}],
            "hashtags": [{"name": "标签"}, {"name": ""}],
            "create_at": 1700000000, "imgs": ["x.png"], "has_video": True,
            "link_award_num": 10, "comment_num": 2, "forward_num": 1,
            "score": 8.5, "play_state": "已玩",
        }
        out = normalize.post_item(link)
        self.assertEqual(out["id"], 123)
        self.assertEqual(out["title"], "标题")
        self.assertEqual(out["author"]["name"], "盒友")
        self.assertEqual(out["author"]["level"], 5)
        self.assertEqual(out["topics"], [{"topic_id": 1, "name": "原神"}])
        self.assertEqual(out["hashtags"], ["标签"])
        self.assertEqual(out["create_at"], "2023-11-15 06:13")
        self.assertEqual(out["stats"], {"likes": 10, "comments": 2, "forwards": 1})
        self.assertEqual(out["url"], "https://www.xiaoheihe.cn/app/bbs/link/123")
        self.assertEqual(out["score"], 8.5)
        self.assertEqual(out["play_state"], "已玩")

    def test_post_item_minimal(self):
        out = normalize.post_item({})
        self.assertNotIn("score", out)
        self.assertNotIn("play_state", out)
        self.assertIsNone(out["url"])

    def test_game_of_topic_of_user_of(self):
        g = normalize.game_of({
            "appid": 1, "name": "游戏", "appicon": "i.png", "online_player": 100,
            "price": {"current": 9, "initial": 10, "discount": 10, "is_lowest": True,
                      "extra": 1},
        })
        self.assertEqual(g["image"], "i.png")
        self.assertEqual(g["price"], {"current": 9, "initial": 10, "discount": 10,
                                      "is_lowest": True})
        self.assertEqual(g["online_player"], 100)

        t = normalize.topic_of({"topic_id": 5, "name": "板块", "pic_url": "p.png",
                                "game": {"app_id": 7, "name": "游戏"}})
        self.assertEqual(t["game"], {"appid": 7, "name": "游戏", "game_type": None})
        self.assertEqual(t["icon"], "p.png")

        u = normalize.user_of({"user_id": 3, "name": "n", "avartar": "v.png",
                               "level_info": 4})
        self.assertEqual(u, {"userid": 3, "name": "n", "avatar": "v.png", "level": 4})


if __name__ == "__main__":
    unittest.main()
