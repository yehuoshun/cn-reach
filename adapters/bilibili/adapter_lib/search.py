from __future__ import annotations
import re
import time
import urllib.parse
from .. import client
from ..client import API, BiliError, get_json, parse_bvid, wbi_mix, wbi_query
from ..client import API, BiliError
from .common import TAG_RE, BJ_OFFSET, _clean, _ts, _bj_time, get_json


class SearchMixin:

    # ───────────────────────── 搜索 ─────────────────────────

    # 公开搜索类型 → (旧版端点 search_type, 对外规范名)
    _SEARCH_TYPES = {
        "video": ("video", "video"),
        "user": ("bili_user", "user"),
        "bili_user": ("bili_user", "user"),
        "live": ("live", "live"),
        "live_room": ("live_room", "live_room"),
        "live_user": ("live_user", "live_user"),
        "article": ("article", "article"),
        "bangumi": ("media_bangumi", "bangumi"),
        "media_bangumi": ("media_bangumi", "bangumi"),
        "movie": ("media_ft", "movie"),
        "media_ft": ("media_ft", "movie"),
    }

    def _search_items(self, kind: str, raw) -> list[dict]:
        """把旧版搜索接口各类型的 result 归一成统一的 items。"""
        if isinstance(raw, dict):
            buckets = []
            for key in ("live_room", "live_user"):
                val = raw.get(key)
                if isinstance(val, list):
                    buckets.extend((key, v) for v in val)
            for key, val in raw.items():
                if key in ("live_room", "live_user"):
                    continue
                if isinstance(val, list):
                    buckets.extend((key, v) for v in val)
        elif isinstance(raw, list):
            buckets = [(kind, v) for v in raw]
        else:
            return []

        items = []
        for sub, v in buckets:
            item = self._search_item(sub, v)
            if item:
                items.append(item)
        return items

    def _search_item(self, kind: str, v: dict) -> dict | None:
        """按类型归一化单条搜索结果；无法识别的条目直接丢弃。"""
        if not isinstance(v, dict):
            return None
        if kind == "video":
            bv = v.get("bvid")
            if not bv:
                return None
            pub = v.get("pubdate") or 0
            return {
                "id": bv,
                "title": _clean(v.get("title")),
                "author": v.get("author"),
                "url": f"https://www.bilibili.com/video/{bv}",
                "play": v.get("play"),
                "danmaku": v.get("video_review"),
                "duration": v.get("duration"),
                "pubdate": _bj_time(pub, "%Y-%m-%d") if pub else None,
                "description": _clean(v.get("description"))[:200],
            }
        if kind == "bili_user":
            mid = v.get("mid")
            if mid is None:
                return None
            name = _clean(v.get("uname"))
            return {
                "id": mid,
                "title": name,
                "author": name,
                "url": f"https://space.bilibili.com/{mid}",
                "mid": mid,
                "fans": v.get("fans"),
                "videos": v.get("videos"),
                "level": v.get("level"),
                "sign": v.get("usign"),
                "cover": v.get("upic"),
                "live": bool(v.get("is_live")),
                "room_id": v.get("room_id"),
            }
        if kind == "live_room":
            rid = v.get("roomid") or v.get("id")
            if not rid:
                return None
            return {
                "id": rid,
                "title": _clean(v.get("title")),
                "author": _clean(v.get("uname")),
                "url": f"https://live.bilibili.com/{rid}",
                "uid": v.get("uid"),
                "cover": v.get("cover") or v.get("user_cover"),
                "online": v.get("online"),
                "area": _clean(v.get("cate_name")),
                "live_status": v.get("live_status"),
                "live_time": v.get("live_time"),
                "tags": v.get("tags"),
            }
        if kind == "live_user":
            uid = v.get("uid")
            if not uid:
                return None
            name = _clean(v.get("uname"))
            return {
                "id": uid,
                "title": name,
                "author": name,
                "url": f"https://space.bilibili.com/{uid}",
                "room_id": v.get("roomid"),
                "live": bool(v.get("is_live")),
                "live_status": v.get("live_status"),
                "cover": v.get("uface"),
                "area": _clean(v.get("cate_name")),
                "tags": v.get("tags"),
                "attentions": v.get("attentions"),
            }
        if kind == "article":
            cv = v.get("id") or v.get("aid")
            if not cv:
                return None
            ts = v.get("pub_time") or v.get("pubdate") or v.get("ctime") or 0
            imgs = v.get("image_urls") or []
            return {
                "id": cv,
                "title": _clean(v.get("title")),
                "author": v.get("author"),
                "url": f"https://www.bilibili.com/read/cv{cv}",
                "description": _clean(v.get("desc"))[:200],
                "pubdate": _bj_time(ts, "%Y-%m-%d") if ts else None,
                "view": v.get("view"),
                "like": v.get("like"),
                "reply": v.get("reply"),
                "category": v.get("category_name"),
                "cover": imgs[0] if imgs else None,
            }
        if kind in ("media_bangumi", "media_ft"):
            sid = v.get("season_id") or v.get("media_id")
            if not sid:
                return None
            ts = v.get("pubtime") or 0
            score = v.get("media_score")
            if isinstance(score, dict):
                score = score.get("score")
            return {
                "id": sid,
                "title": _clean(v.get("title")),
                "author": v.get("org_title") or None,
                "url": v.get("goto_url") or v.get("url")
                       or f"https://www.bilibili.com/bangumi/play/ss{sid}",
                "description": _clean(v.get("desc"))[:200],
                "cover": v.get("cover"),
                "pubdate": _bj_time(ts, "%Y-%m-%d") if ts else None,
                "season_type_name": v.get("season_type_name"),
                "media_score": score,
                "ep_size": v.get("ep_size"),
                "index_show": v.get("index_show"),
            }
        return None

    def search(self, keyword: str, page: int = 1, page_size: int = 20,
               order: str = "totalrank", limit: int | None = None,
               search_type: str = "video") -> dict:
        """关键词搜索，支持 video / user / live / live_room / live_user / article / bangumi / movie。

        走旧版搜索接口（不需要 wbi 签名，匿名也能用）；order 只对 video 生效。
        """
        key = str(search_type or "video").strip().lower()
        if key not in self._SEARCH_TYPES:
            raise BiliError(
                f"不支持的搜索类型：{search_type}（可选："
                + ", ".join(sorted(set(v[1] for v in self._SEARCH_TYPES.values())))
                + "）", kind="api")
        upstream_type, canon = self._SEARCH_TYPES[key]
        params = {
            "search_type": upstream_type,
            "keyword": keyword,
            "page": page,
            "page_size": page_size,
        }
        if upstream_type == "video":
            params["order"] = order
        q = urllib.parse.urlencode(params)
        data = get_json(f"{API}/x/web-interface/search/type?{q}", self.cookie).get("data") or {}
        raw = data.get("result")
        if raw is None:
            raise BiliError(f"搜索无结果或接口异常：{data.get('message') or data}", kind="not_found")

        items = self._search_items(upstream_type, raw)
        if limit and len(items) > limit:
            items = items[:limit]
        return {"platform": self.name, "query": keyword, "order": order,
                "search_type": canon, "count": len(items), "items": items}
