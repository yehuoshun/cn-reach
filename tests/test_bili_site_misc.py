from tests.test_bili_site import Recorder, run
import unittest
from unittest import mock
from adapters.bilibili import client as C
from adapters.bilibili.capabilities import site as S


from tests._bili_site_fixtures import (ART_LIST, ARTICLE_RANK, BANGUMI_LIST, HOME_FEED, LIVE_ROOMS, LIVE_STREAM, POPULAR_SERIES, RANK, RELATION, TIMELINE, FOLDER_LIST)

class UserArticlesTest(unittest.TestCase):
    def test_articles_normalized(self):
        rec = Recorder(ART_LIST)
        with mock.patch.object(C, "get_json", rec):
            out = run("user_articles", mid=2, page=1, page_size=20)
        self.assertIn("/x/space/article?mid=2&pn=1&ps=20", rec.urls[0])
        self.assertEqual(out["total"], 1)
        it = out["items"][0]
        self.assertEqual(it["id"], 53711426)
        self.assertEqual(it["title"], "专栏标题")
        self.assertEqual(it["author"], "UP甲")
        self.assertEqual(it["category"], "全部笔记")
        self.assertEqual(it["url"], "https://www.bilibili.com/read/cv53711426")
        self.assertEqual(it["published_at"], "2023-11-15 06:13")


class UserFavFoldersTest(unittest.TestCase):
    def test_fav_folders_normalized(self):
        rec = Recorder(FOLDER_LIST)
        with mock.patch.object(C, "get_json", rec):
            out = run("user_fav_folders", up_mid=8047632)
        self.assertIn("/x/v3/fav/folder/created/list?up_mid=8047632", rec.urls[0])
        self.assertEqual(out["total"], 1)
        it = out["items"][0]
        self.assertEqual(it["fid"], 40267484)
        self.assertEqual(it["title"], "收藏夹甲")
        self.assertEqual(it["media_count"], 10)
        self.assertEqual(it["url"], "https://space.bilibili.com/8047632/favlist?fid=4026748432")


class LiveRoomsTest(unittest.TestCase):
    def test_rooms_flattened_and_deduped(self):
        rec = Recorder(LIVE_ROOMS)
        with mock.patch.object(C, "get_json", rec):
            out = run("live_rooms", limit=5)
        self.assertIn("/xlive/web-interface/v1/index/getList?platform=web", rec.urls[0])
        self.assertEqual(out["count"], 2)
        first = out["items"][0]
        self.assertEqual(first["room_id"], 1001)
        self.assertEqual(first["title"], "房间甲")
        self.assertEqual(first["uname"], "主播甲")
        self.assertEqual(first["area"], "游戏")
        self.assertEqual(first["url"], "https://live.bilibili.com/1001")


class ArticleRankTest(unittest.TestCase):
    def test_article_rank_normalized(self):
        rec = Recorder(ARTICLE_RANK)
        with mock.patch.object(C, "get_json", rec):
            out = run("article_rank", limit=1)
        self.assertEqual(rec.urls[0], "https://api.bilibili.com/x/article/rank/list")
        self.assertEqual(out["total"], 2)
        self.assertEqual(out["count"], 1)
        it = out["items"][0]
        self.assertEqual(it["rank"], 1)
        self.assertEqual(it["id"], "cv54248355")
        self.assertEqual(it["title"], "专栏甲")
        self.assertEqual(it["author"], "专栏UP")
        self.assertEqual(it["category"], "动画")
        self.assertEqual(it["published_at"], "2023-11-15 06:13")
        self.assertEqual(it["stats"]["view"], 10)
        self.assertEqual(it["url"], "https://www.bilibili.com/read/cv54248355")

    def test_empty_raises(self):
        with mock.patch.object(C, "get_json", Recorder({"code": 0, "data": []})):
            with self.assertRaises(C.BiliError) as cm:
                run("article_rank")
        self.assertEqual(cm.exception.kind, "not_found")


class PopularSeriesTest(unittest.TestCase):
    def test_series_normalized(self):
        rec = Recorder(POPULAR_SERIES)
        with mock.patch.object(C, "get_json", rec):
            out = run("popular_series", limit=1)
        self.assertIn("/x/web-interface/popular/series/list", rec.urls[0])
        self.assertEqual(out["total"], 2)
        self.assertEqual(out["count"], 1)
        it = out["items"][0]
        self.assertEqual(it["number"], 405)
        self.assertEqual(it["subject"], "万妖城怪谈")
        self.assertEqual(it["name"], "2026第405期 12.18 - 12.24")
        self.assertEqual(it["url"], "https://www.bilibili.com/v/popular/series?num=405")

    def test_empty_raises(self):
        with mock.patch.object(C, "get_json", Recorder({"code": 0, "data": {"list": []}})):
            with self.assertRaises(C.BiliError) as cm:
                run("popular_series")
        self.assertEqual(cm.exception.kind, "not_found")


class HomeFeedTest(unittest.TestCase):
    def test_home_feed_normalized(self):
        rec = Recorder(HOME_FEED)
        with mock.patch.object(C, "get_json", rec):
            out = run("home_feed", limit=1)
        self.assertIn(
            "/x/web-interface/wbi/index/top/feed/rcmd?ps=1&fresh_type=3&version=1",
            rec.urls[0])
        self.assertEqual(out["count"], 1)
        it = out["items"][0]
        self.assertEqual(it["id"], "BV1aaaaaaaa")
        self.assertEqual(it["aid"], 117851721634135)
        self.assertEqual(it["title"], "首页视频甲")
        self.assertEqual(it["author"], "UP甲")
        self.assertEqual(it["url"], "https://www.bilibili.com/video/BV1aaaaaaaa")
        self.assertEqual(it["duration_hms"], "02:00")
        self.assertEqual(it["pubdate"], "2023-11-15 06:13")
        self.assertEqual(it["stats"]["view"], 100)
        self.assertEqual(it["reason"], "为你推荐")

    def test_empty_raises(self):
        with mock.patch.object(C, "get_json", Recorder({"code": 0, "data": {"item": []}})):
            with self.assertRaises(C.BiliError) as cm:
                run("home_feed")
        self.assertEqual(cm.exception.kind, "not_found")


if __name__ == "__main__":
    unittest.main()
