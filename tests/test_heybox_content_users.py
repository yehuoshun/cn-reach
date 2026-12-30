from __future__ import annotations
from tests.test_heybox_content import _Base
import unittest
from unittest import mock
from adapters.heybox import client
from adapters.heybox.adapter import HeyBoxAdapter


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
