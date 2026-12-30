from __future__ import annotations
from tests.test_heybox_content import _Base
import unittest
from unittest import mock
from adapters.heybox import client
from adapters.heybox.adapter import HeyBoxAdapter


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
