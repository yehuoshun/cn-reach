# -*- coding: utf-8 -*-
"""小黑盒内容 / 游戏 / 用户 / 赛事能力的离线归一化测试（mock 网络层）。"""
from __future__ import annotations

import unittest
from unittest import mock

from adapters.heybox import client
from adapters.heybox.adapter import HeyBoxAdapter


class _Base(unittest.TestCase):
    def setUp(self):
        self.ad = HeyBoxAdapter()

    def _call(self, name, **kwargs):
        return self.ad.call(name, **kwargs)


class ContentCapabilitiesTest(_Base):
    def test_search_general_mixed_types(self):
        payload = {"items": [
            {"type": "link", "info": {"linkid": 1, "title": "帖子", "description": "d",
                                      "user": {"userid": "1", "username": "u"}}},
            {"type": "game", "info": {"appid": 2, "name": "游戏"}},
            {"type": "user", "info": {"userid": "3", "username": "玩家"}},
            {"type": "hashtag", "info": {"hashtag_id": 4, "name": "#标签", "link_num": 5}},
            {"type": "filter_tag", "info": {"filter_tags": [{"text": "筛选", "tag": "t"}]}},
            {"type": "unknown", "info": {"title": "x", "desc": "y", "image": "i.png",
                                         "url": "u"}},
        ]}
        with mock.patch.object(client, "get_result", return_value=payload) as gr:
            out = self._call("search", keyword="原神")
        self.assertEqual(out["platform"], "heybox")
        self.assertEqual(out["search_type"], "general")
        self.assertEqual(out["count"], 6)
        self.assertFalse(out["has_more"])
        self.assertEqual([it["type"] for it in out["items"]],
                         ["link", "game", "user", "hashtag", "filter_tag", "unknown"])
        self.assertEqual(out["items"][0]["id"], 1)
        self.assertEqual(out["items"][1]["appid"], 2)
        self.assertEqual(out["items"][2]["name"], "玩家")
        self.assertEqual(out["items"][3]["count"], 5)
        self.assertEqual(out["items"][4]["tags"], [{"text": "筛选", "tag": "t"}])
        self.assertEqual(out["items"][5]["url"], "u")
        params = gr.call_args[0][1]
        self.assertEqual(gr.call_args[0][0], "/bbs/app/api/general/search/v1")
        self.assertEqual(params["q"], "原神")
        self.assertEqual(params["search_type"], "general")
        self.assertEqual(params["offset"], 0)
        self.assertEqual(params["is_pull_down"], 0)
        self.assertNotIn("sort_filter", params)

    def test_search_filters_passed(self):
        with mock.patch.object(client, "get_result", return_value={"items": []}) as gr:
            out = self._call("search", keyword="原神", search_type="link", limit=5, offset=10,
                             sort="create_date", time_range="7d", game_type="pc",
                             filter_tag="f")
        params = gr.call_args[0][1]
        self.assertEqual(params["limit"], 5)
        self.assertEqual(params["offset"], 10)
        self.assertEqual(params["is_pull_down"], 1)
        self.assertEqual(params["sort_filter"], "create_date")
        self.assertEqual(params["time_range"], "7d")
        self.assertEqual(params["game_type"], "pc")
        self.assertEqual(params["filter_tag"], "f")
        self.assertFalse(out["has_more"])

    def test_search_has_more_and_limit(self):
        payload = {"items": [{"type": "link", "info": {"linkid": i}} for i in range(6)]}
        with mock.patch.object(client, "get_result", return_value=payload):
            out = self._call("search", keyword="x", limit=5)
        self.assertEqual(out["count"], 5)
        self.assertTrue(out["has_more"])

    def test_search_invalid_params_rejected_before_request(self):
        cases = ({"search_type": "user"}, {"sort": "bad"}, {"time_range": "1d"},
                 {"limit": 0}, {"offset": -1})
        for kw in cases:
            with self.subTest(kw=kw), \
                 mock.patch.object(client, "get_result") as gr, \
                 self.assertRaises(ValueError):
                self._call("search", keyword="x", **kw)
            gr.assert_not_called()

    def test_suggest(self):
        payload = {"suggestions": [
            {"text": "<b>黑神话</b>", "type": "game", "desc": "d", "img": "i.png"},
            {"text": "x"},
        ]}
        with mock.patch.object(client, "get_result", return_value=payload) as gr:
            out = self._call("suggest", keyword="黑", limit=5)
        self.assertEqual(out["count"], 2)
        self.assertEqual(out["items"][0], {"text": "黑神话", "type": "game", "desc": "d",
                                           "image": "i.png"})
        self.assertEqual(gr.call_args[0][0], "/bbs/app/api/search/suggestion/v2")
        self.assertEqual(gr.call_args[0][1], {"q": "黑"})

    def test_hot_search(self):
        payload = {"default_q": "默认", "Lists": [
            {"head_text": "热搜", "is_hot": True, "items": [
                {"text": "词1", "report": {"type": "link", "id": 1}, "image": "i.png"},
                {"text": "词2"},
            ]},
        ]}
        with mock.patch.object(client, "get_result", return_value=payload):
            out = self._call("hot_search", limit=10)
        self.assertEqual(out["default_keyword"], "默认")
        self.assertEqual(out["count"], 2)
        self.assertEqual(out["items"][0], {"text": "词1", "group": "热搜", "is_hot": True,
                                           "report_type": "link", "report_id": 1,
                                           "image": "i.png"})
        self.assertEqual(out["items"][1]["image"], "")

    def test_feed(self):
        payload = {"links": [{"linkid": i, "title": f"t{i}", "create_at": 1700000000}
                             for i in range(3)]}
        with mock.patch.object(client, "get_result", return_value=payload) as gr:
            out = self._call("feed", limit=2, offset=10)
        self.assertEqual(out["count"], 2)
        self.assertTrue(out["has_more"])
        self.assertEqual(out["items"][0]["title"], "t0")
        self.assertEqual(gr.call_args[0][0], "/bbs/app/feeds")
        self.assertEqual(gr.call_args[0][1], {"offset": 10, "pull": 0, "dw": 604})

    def test_banner(self):
        payload = {"topic_banner": {
            "top_topics": [{"topic_id": 1, "name": "热门"}],
            "subscribed_topics": [{"topic_id": 2, "name": "订阅"}],
        }}
        with mock.patch.object(client, "get_result", return_value=payload):
            out = self._call("banner")
        self.assertEqual(out["count"], 2)
        self.assertEqual([it["group"] for it in out["items"]], ["top_topics", "subscribed_topics"])
        self.assertEqual(out["items"][0]["name"], "热门")

    def test_topic_categories(self):
        payload = {
            "latest_hot_topics": {"name": "近期热门", "children": [{"topic_id": 1, "name": "a"}]},
            "recommend_for_user_topics": {"name": "为你推荐",
                                          "children": [{"topic_id": 2, "name": "b"}]},
            "subscribed_topics": {"name": "我的偏好", "children": []},
        }
        with mock.patch.object(client, "get_result", return_value=payload):
            out = self._call("topic_categories")
        self.assertEqual(out["count"], 2)
        self.assertEqual([g["count"] for g in out["groups"]], [1, 1, 0])
        self.assertEqual([it["group"] for it in out["items"]],
                         ["latest_hot_topics", "recommend_for_user_topics"])

    def test_topic_menu(self):
        payload = {
            "menu": [{"menu_id": 1, "title": " 头条 ", "type": "link", "appid": 5,
                      "topic_id": 2}],
            "topic": {"topic_id": 2, "name": "板块"},
        }
        with mock.patch.object(client, "get_result", return_value=payload) as gr:
            out = self._call("topic_menu", topic_id=2)
        self.assertEqual(out["count"], 1)
        self.assertEqual(out["items"][0], {"menu_id": 1, "title": "头条", "type": "link",
                                           "appid": 5, "topic_id": 2})
        self.assertEqual(out["topic"]["topic_id"], 2)
        self.assertEqual(gr.call_args[0][1], {"topic_id": 2})

    def test_topic_feeds(self):
        payload = {"links": [{"linkid": 1, "title": "p"}],
                   "sort_filter": [{"key": "hot-rank", "text": " 热度 "}]}
        with mock.patch.object(client, "get_result", return_value=payload) as gr:
            out = self._call("topic_feeds", topic_id=5, limit=1, offset=0, sort="hot-rank")
        self.assertEqual(gr.call_args[0][1],
                         {"topic_id": 5, "offset": 0, "limit": 1, "sort_filter": "hot-rank"})
        self.assertEqual(out["sort_options"], [{"key": "hot-rank", "text": "热度"}])
        self.assertEqual(out["count"], 1)
        self.assertTrue(out["has_more"])

    def test_related(self):
        payload = {
            "related_links": {"link_infos": [{"linkid": 2, "title": "相关帖"}]},
            "related_topics": {"topic_infos": [{"topic_id": 3, "name": "相关板块"}]},
        }
        with mock.patch.object(client, "get_result", return_value=payload) as gr:
            out = self._call("related", link_id="1", limit=10)
        self.assertEqual(gr.call_args[0][1], {"link_id": "1"})
        self.assertEqual(out["count"], 2)
        self.assertEqual([it["type"] for it in out["items"]], ["link", "topic"])
        self.assertEqual(out["items"][1]["name"], "相关板块")

    def test_wiki_search(self):
        payload = {"wiki_infos": [{
            "wiki_id": 1, "appid": 2, "name": "W", "icon": "i", "head_image": "h",
            "game_type": "pc", "article_num": 3, "edit_num": 4, "admin_num": 5,
        }]}
        with mock.patch.object(client, "get_result", return_value=payload) as gr:
            out = self._call("wiki_search", keyword="x", limit=20, offset=0)
        self.assertEqual(gr.call_args[0][1], {"q": "x", "offset": 0, "limit": 20})
        self.assertEqual(out["count"], 1)
        self.assertEqual(out["items"][0]["wiki_id"], 1)
        self.assertFalse(out["has_more"])


class GamesCapabilitiesTest(_Base):
    def test_hot_games(self):
        payload = {"game_list": [{
            "appid": 1, "name": "G", "score": 8.1, "appicon": "i.png",
            "online_player": 1000,
            "price": {"current": 10, "initial": 20, "discount": 50, "is_lowest": False},
        }]}
        with mock.patch.object(client, "get_result", return_value=payload) as gr:
            out = self._call("hot_games", limit=5, offset=0)
        self.assertEqual(gr.call_args[0][1], {"offset": 0, "limit": 5})
        self.assertEqual(out["count"], 1)
        self.assertEqual(out["items"][0]["image"], "i.png")
        self.assertEqual(out["items"][0]["price"]["discount"], 50)
        self.assertFalse(out["has_more"])

    def test_game_detail(self):
        payload = {
            "appid": 1, "steam_appid": 2, "name": "G", "name_en": "GEn", "game_type": "pc",
            "score": 8.2, "score_desc": "好", "impression_score": 9, "follow_num": 10,
            "is_free": False, "is_release": True, "platforms": ["pc"], "image": "i.png",
            "appicon": "icon.png", "share_url": "s", "about_the_game": "<p>介绍</p>",
            "price": {"current": 1, "initial": 2, "discount": 50, "is_lowest": True,
                      "lowest_price": 0.5, "deadline_date": "2026-01-01"},
            "screenshots": [{"type": "a", "url": "u", "thumbnail": "t"}],
            "common_tags": [{"desc_list": ["<b>标签</b>", "动作"]}],
            "comment_stats": {"score_comment": 100, "expect_num": 10, "star_1": 1,
                              "star_2": 2, "star_3": 3, "star_4": 4, "star_5": 5,
                              "extra": 0},
            "topic_detail": {"topic_id": 7, "name": "板块"},
        }
        with mock.patch.object(client, "get_result", return_value=payload) as gr:
            out = self._call("game", appid=1)
        self.assertEqual(gr.call_args[0][1], {"appid": 1})
        self.assertEqual(out["about_the_game"], "介绍")
        self.assertEqual(out["icon"], "icon.png")
        self.assertEqual(out["tags"], ["标签", "动作"])
        self.assertEqual(out["price"]["lowest_price"], 0.5)
        self.assertNotIn("extra", out["comment_stats"])
        self.assertEqual(out["screenshots"][0]["url"], "u")
        self.assertEqual(out["topic"]["topic_id"], 7)

    def test_game_infos(self):
        payload = {"base_infos": [
            {"appid": 3, "name": "A"},
            {"steam_appid": 4, "name": "B"},
        ]}
        with mock.patch.object(client, "get_result", return_value=payload) as gr:
            out = self._call("game_infos", appids="3,4")
        self.assertEqual(gr.call_args[0][1], {"appids": "3,4"})
        self.assertEqual([it["appid"] for it in out["items"]], [3, 4])
        self.assertEqual(out["count"], 2)

    def test_game_intro(self):
        payload = {
            "steam_appid": 1, "name": " <b>G</b> ", "game_type": "pc",
            "release_date": "2020", "developers": [{"value": "Dev"}],
            "publishers": [{"value": "Pub"}], "about_the_game": "<p>说明</p>",
            "pc_requirements": {"minimum": "<p>min</p>", "recommended": "rec"},
        }
        with mock.patch.object(client, "get_result", return_value=payload) as gr:
            out = self._call("game_intro", steam_appid=1)
        self.assertEqual(gr.call_args[0][1], {"steam_appid": 1, "return_json": 1})
        self.assertEqual(out["name"], "G")
        self.assertEqual(out["developers"], ["Dev"])
        self.assertEqual(out["publishers"], ["Pub"])
        self.assertEqual(out["about_the_game"], "说明")
        self.assertEqual(out["requirements"], {"minimum": "min", "recommended": "rec"})

    def test_game_posts(self):
        payload = {
            "links": [{"linkid": 1, "title": "评价", "score": 8, "play_state": "100h"}],
            "game_comment_num": 50, "total_page": 5,
        }
        with mock.patch.object(client, "get_result", return_value=payload) as gr:
            out = self._call("game_posts", appid=1, limit=1, offset=0)
        self.assertEqual(gr.call_args[0][1], {"appid": 1, "offset": 0, "limit": 1})
        self.assertEqual(out["total_comments"], 50)
        self.assertEqual(out["total_page"], 5)
        self.assertEqual(out["count"], 1)
        self.assertTrue(out["has_more"])
        self.assertEqual(out["items"][0]["score"], 8)
        self.assertEqual(out["items"][0]["play_state"], "100h")


class UsersCapabilitiesTest(_Base):
    def test_user_profile(self):
        payload = {"account_detail": {
            "userid": "5", "username": "玩家", "avatar": "a.png",
            "level_info": {"level": 6}, "signature": "<p>签名</p>", "ip_location": "上海",
            "bbs_info": {"follow_num": 1, "fan_num": 2, "post_link_num": 3,
                         "be_favoured_num": 4, "awd_num": 5},
        }}
        with mock.patch.object(client, "get_result", return_value=payload) as gr:
            out = self._call("user", userid="5")
        self.assertEqual(gr.call_args[0][1], {"userid": "5"})
        self.assertEqual(out["userid"], "5")
        self.assertEqual(out["name"], "玩家")
        self.assertEqual(out["avatar"], "a.png")
        self.assertEqual(out["level"], 6)
        self.assertEqual(out["signature"], "签名")
        self.assertEqual(out["ip_location"], "上海")
        self.assertEqual(out["stats"], {"follow": 1, "fans": 2, "posts": 3, "liked": 4,
                                        "likes_given": 5})

    def test_user_profile_top_level_fallback(self):
        payload = {"userid": "6", "username": "x"}
        with mock.patch.object(client, "get_result", return_value=payload):
            out = self._call("user", userid="6")
        self.assertEqual(out["userid"], "6")
        self.assertEqual(out["name"], "x")
        self.assertEqual(out["stats"]["fans"], None)

    def test_user_posts(self):
        payload = {
            "post_links": [{"linkid": 1, "title": "p"}],
            "user": {"userid": "5", "username": "玩家"},
            "total_page": 2,
        }
        with mock.patch.object(client, "get_result", return_value=payload) as gr:
            out = self._call("user_posts", userid="5", limit=1, offset=0)
        self.assertEqual(gr.call_args[0][1], {"userid": "5", "offset": 0, "limit": 1})
        self.assertEqual(out["user"]["name"], "玩家")
        self.assertEqual(out["count"], 1)
        self.assertTrue(out["has_more"])
        self.assertEqual(out["total_page"], 2)


class MatchesCapabilitiesTest(_Base):
    def test_match_games(self):
        payload = {"games": [
            {"appid": 1, "name": "LOL", "img": " i.png ", "league_type_list": [1, 2]},
            {"appid": 2, "name": "H", "is_hidden": True},
        ]}
        with mock.patch.object(client, "get_result", return_value=payload) as gr:
            out = self._call("match_games")
        self.assertEqual(gr.call_args[0][0], "/oa/match/game/list/data")
        self.assertEqual(out["count"], 2)
        self.assertEqual(out["items"][0]["image"], "i.png")
        self.assertEqual(out["items"][0]["league_types"], [1, 2])
        self.assertIsNone(out["items"][1]["image"])
        self.assertTrue(out["items"][1]["hidden"])

    def test_match_leagues(self):
        payload = {"leagues": [{
            "league_id": 10, "appid": 1, "name": "S赛", "desc": "<b>d</b>", "icon": "i",
            "team_num": 16, "start_time": 1700000000, "end_time": 1700600000,
            "closest_match_time": 1700100000,
        }], "total": 1}
        with mock.patch.object(client, "get_result", return_value=payload) as gr:
            out = self._call("match_leagues", appid=1)
        self.assertEqual(gr.call_args[0][1], {"appid": 1})
        self.assertEqual(out["total"], 1)
        item = out["items"][0]
        self.assertEqual(item["desc"], "d")
        self.assertEqual(item["start_time"], "2023-11-15 06:13")
        self.assertEqual(item["start_timestamp"], 1700000000)

    def test_match_list_with_league(self):
        payload = {"match_list": [{
            "id": 1, "hash_tag_id": 2, "hash_tag_name": "h", "team1_id": 10,
            "team1_name": "A", "team1_score": 2, "team2_id": 20, "team2_name": "B",
            "team2_score": 1, "start_time": 1700000000, "state": 1, "bo": 3,
            "link_id": 9,
        }]}
        with mock.patch.object(client, "get_result", return_value=payload) as gr:
            out = self._call("match_list", appid=1, league_id="10", limit=1, offset=0)
        self.assertEqual(gr.call_args[0][0], "/oa/match/match/list/data")
        self.assertEqual(gr.call_args[0][1],
                         {"appid": 1, "offset": 0, "limit": 1, "league_id": "10"})
        self.assertEqual(out["count"], 1)
        self.assertTrue(out["has_more"])
        item = out["items"][0]
        self.assertEqual(item["team1"], {"id": 10, "name": "A", "score": 2})
        self.assertEqual(item["team2"], {"id": 20, "name": "B", "score": 1})
        self.assertEqual(item["start_time"], "2023-11-15 06:13")

    def test_match_list_without_league_omits_param(self):
        with mock.patch.object(client, "get_result", return_value={"match_list": []}) as gr:
            out = self._call("match_list", appid=1)
        self.assertNotIn("league_id", gr.call_args[0][1])
        self.assertIsNone(out["league_id"])
        self.assertEqual(out["count"], 0)


if __name__ == "__main__":
    unittest.main()
