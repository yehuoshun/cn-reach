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


# ───────────────────────── 能力层（mock 网络） ─────────────────────────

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


class CookiePathTest(unittest.TestCase):
    """cookie 文件查找顺序：环境变量 → 工作区 config → 仓库 config → 旧 OpenClaw 布局。"""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.ws = self.root / "ws"
        self.repo = self.root / "ws" / "code" / "cn-reach"
        self.ws.mkdir(parents=True)
        self.repo.mkdir(parents=True)

        env = mock.patch.dict(os.environ, {}, clear=False)
        env.start()
        self.addCleanup(env.stop)
        for key in ("CNREACH_BILI_COOKIE", "BILI_COOKIE_FILE"):
            os.environ.pop(key, None)

        for name, value in (("workspace_root", lambda: self.ws), ("REPO_ROOT", self.repo)):
            p = mock.patch.object(C, name, value)
            p.start()
            self.addCleanup(p.stop)

    def _touch(self, path, text="SESSDATA=x; bili_jct=y"):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def test_env_var_wins_over_files(self):
        self._touch(self.ws / "config" / "bilibili.txt")
        os.environ["CNREACH_BILI_COOKIE"] = str(self.root / "elsewhere.txt")
        self.assertEqual(C.cookie_path(), self.root / "elsewhere.txt")

    def test_second_env_var_alone_also_works(self):
        os.environ["BILI_COOKIE_FILE"] = str(self.root / "legacy.txt")
        self.assertEqual(C.cookie_path(), self.root / "legacy.txt")

    def test_workspace_config_beats_repo_config(self):
        # 仓库里放的是优先级更高的文件名，工作区放的是低优先级的 bilibili.txt：
        # 仍然取工作区 —— 目录优先于文件名顺序。
        self._touch(self.repo / "config" / "bilibili_cookies.txt")
        ws_cookie = self._touch(self.ws / "config" / "bilibili.txt")
        self.assertEqual(C.cookie_path(), ws_cookie)

    def test_workspace_name_order(self):
        second = self._touch(self.ws / "config" / "bilibili.txt")
        self._touch(self.ws / "config" / "bilibili_cookies.txt")
        self.assertEqual(C.cookie_path().name, "bilibili_cookies.txt")
        (self.ws / "config" / "bilibili_cookies.txt").unlink()
        self.assertEqual(C.cookie_path(), second)

    def test_repo_config_used_when_workspace_empty(self):
        repo_cookie = self._touch(self.repo / "config" / "bilibili_cookies.txt")
        self.assertEqual(C.cookie_path(), repo_cookie)

    def test_falls_back_to_workspace_convention(self):
        self.assertEqual(C.cookie_path(), self.ws / "config" / "bilibili_cookies.txt")

    def test_candidates_end_with_legacy_path(self):
        self.assertEqual(C.cookie_candidates()[-1], C.LEGACY_COOKIE)

    def test_load_cookie_reads_the_discovered_file(self):
        self._touch(self.ws / "config" / "bilibili.txt", "SESSDATA=abc\n")
        self.assertEqual(C.load_cookie(), "SESSDATA=abc")

    def test_load_cookie_empty_when_missing(self):
        self.assertEqual(C.load_cookie(), "")


class FrozenRootTest(unittest.TestCase):
    """PyInstaller 冻结后 __file__ 在 _MEIxxxx 临时目录，要找 exe 所在目录。"""

    def test_frozen_uses_executable_dir(self):
        exe = Path(tempfile.gettempdir()) / "cn-reach-fake" / "cn-reach.exe"
        with mock.patch.object(C.sys, "frozen", True, create=True), \
                mock.patch.object(C.sys, "executable", str(exe)):
            self.assertEqual(C._app_root(), exe.parent.resolve())

    def test_dev_uses_repo_root(self):
        self.assertEqual(C._app_root(), Path(C.__file__).resolve().parents[2])


class RegistryTest(unittest.TestCase):
    def test_get_adapter(self):
        from adapters import get_adapter, list_adapters
        self.assertIn("bilibili", list_adapters())
        self.assertEqual(get_adapter("bilibili").name, "bilibili")

    def test_unknown_platform(self):
        from adapters import get_adapter
        with self.assertRaises(KeyError):
            get_adapter("nope")


if __name__ == "__main__":
    unittest.main()
