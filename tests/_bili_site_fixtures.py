import unittest
from unittest import mock
from adapters.bilibili import client as C
from adapters.bilibili.capabilities import site as S


# ───────────────────────── 新增：时间表 / 榜单 / 用户列表 / 直播 ─────────────────────────

TIMELINE = {"code": 0, "result": [{
    "date": "12-27", "date_ts": 1798300800, "day_of_week": 6, "is_today": True,
    "episodes": [{"episode_id": 8558174, "season_id": 374576, "title": "番甲",
                  "pub_index": "第18话", "pub_time": "10:00", "pub_ts": 1700000000,
                  "cover": "c.jpg", "published": 1}],
}]}

RANK = {"code": 0, "data": {"list": [{
    "rank": 1, "season_id": 33001, "title": "番乙", "cover": "c.jpg",
    "rating": {"score": 9.7}, "new_ep": {"desc": "更新至第 10 话"},
    "desc": "简介", "badge": "热播", "stat": {"follow": 100},
    "url": "https://www.bilibili.com/bangumi/play/ss33001",
}]}}

ART_LIST = {"code": 0, "data": {
    "articles": [{"id": 53711426, "title": "专栏标题", "summary": "摘要",
                  "banner_url": "b.jpg", "category": {"name": "全部笔记"},
                  "author": {"mid": 2, "name": "UP甲"}, "pub_time": 1700000000}],
    "pn": 1, "ps": 20, "count": 1,
}}

FOLDER_LIST = {"code": 0, "data": {
    "count": 1, "has_more": False,
    "list": [{"id": 4026748432, "fid": 40267484, "title": "收藏夹甲",
              "upper": {"mid": 8047632, "name": "UP乙"}, "media_count": 10,
              "intro": "", "cover": "f.jpg", "is_top": False,
              "ctime": 1700000000, "mtime": 1700000000}],
}}

LIVE_STREAM = {"code": 0, "data": {
    "room_id": 1779918580, "live_status": 1,
    "playurl_info": {"playurl": {"stream": [{
        "protocol_name": "http_stream",
        "format": [{"format_name": "flv", "codec": [{
            "codec_name": "avc", "current_qn": 10000, "accept_qn": [10000, 10001],
            "base_url": "/live-bvc/stream.flv",
            "url_info": [{"host": "https://cdn.example.com", "extra": "a=1&b=2",
                          "stream_ttl": 60}],
        }]}],
    }]}},
}}

LIVE_ROOMS = {"code": 0, "data": {
    "room_list": [{"module_info": {"title": "热门"},
                   "list": [{"roomid": 1001, "title": "房间甲", "uname": "主播甲",
                             "cover": "r.jpg", "online": 999, "area_v2_name": "游戏",
                             "area_v2_parent_name": "单机"}]}],
    "recommend_room_list": [{"roomid": 1001, "title": "重复"},
                            {"roomid": 1002, "title": "房间乙"}],
}}

RELATION = {"code": 0, "data": {
    "total": 1, "list": [{"mid": 501, "uname": "甲", "face": "f.jpg", "sign": "签名"}],
}}

BANGUMI_LIST = {"code": 0, "data": {
    "total": 1, "list": [{"season_id": 33001, "media_id": 1001, "title": "番剧甲",
                          "season_type_name": "番剧", "cover": "f.jpg",
                          "new_ep": {"index_show": "更新至第 10 话"},
                          "total_count": 12, "follow_status": 2,
                          "url": "https://www.bilibili.com/bangumi/play/ss33001"}],
}}

ARTICLE_RANK = {"code": 0, "data": [
    {"id": 54248355, "title": "专栏甲", "summary": "摘要甲", "banner_url": "b.jpg",
     "image_urls": ["i.jpg"], "publish_time": 1700000000, "ctime": 1700000000,
     "words": 1200, "category": {"id": 1, "name": "动画"},
     "author": {"mid": 7, "name": "专栏UP"},
     "stats": {"view": 10, "like": 3, "coin": 2, "favorite": 1,
               "reply": 5, "share": 6, "dislike": 0}},
    {"id": 2, "title": "专栏乙"},
]}

POPULAR_SERIES = {"code": 0, "data": {"list": [
    {"number": 405, "subject": "万妖城怪谈", "status": 2, "name": "2026第405期 12.18 - 12.24"},
    {"number": 404, "subject": "上一期", "status": 2, "name": "2026第404期 12.11 - 12.17"},
]}}

HOME_FEED = {"code": 0, "data": {"item": [
    {"id": 117851721634135, "bvid": "BV1aaaaaaaa", "cid": 1, "goto": "av",
     "uri": "https://www.bilibili.com/video/BV1aaaaaaaa", "pic": "p.jpg",
     "title": "首页视频甲", "duration": 120, "pubdate": 1700000000,
     "owner": {"mid": 9, "name": "UP甲"},
     "stat": {"view": 100, "like": 7, "danmaku": 5, "vt": 88},
     "rcmd_reason": {"content": "为你推荐"}},
    {"id": 2, "bvid": "BV1bbbbbbbb", "title": "乙"},
]}}
