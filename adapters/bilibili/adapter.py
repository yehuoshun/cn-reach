"""B站适配器：搜索 / 视频详情 / 字幕 / 评论。

只读。不提供任何写操作（收藏、关注、发评论）。
"""
from __future__ import annotations

import re
import time
import urllib.parse

from . import client
from .client import API, BiliError, get_json, parse_bvid, wbi_mix, wbi_query

TAG_RE = re.compile(r"<[^>]+>")

# 统一按北京时间（UTC+8）渲染，不依赖本机时区 —— Linux / macOS / Windows 结果一致。
BJ_OFFSET = 8 * 3600


def _clean(text: str | None) -> str:
    return TAG_RE.sub("", text or "").strip()


def _ts(sec: float | int | None) -> str:
    s = int(sec or 0)
    return f"{s // 60:02d}:{s % 60:02d}"


def _bj_time(ts: float | int | None, fmt: str = "%Y-%m-%d %H:%M") -> str:
    """epoch 秒 → 北京时间字符串（用 gmtime+偏移，不调 localtime，跨平台确定）。"""
    return time.strftime(fmt, time.gmtime(int(ts or 0) + BJ_OFFSET))


class BilibiliAdapter:
    name = "bilibili"
    title = "B站 / Bilibili"
    # 后端按优先级排列；目前只有官方 web API + cookie 一条路
    backends = ["web-api"]
    active_backend = "web-api"

    def __init__(self, cookie: str | None = None):
        self.cookie = cookie if cookie is not None else client.load_cookie()

    # ───────────────────────── 能力注册表 ─────────────────────────

    def capabilities(self) -> list[dict]:
        """列出全部能力（名字 / 说明 / 是否需要登录态 / 参数），不含端点细节。"""
        from .capabilities import catalog
        return catalog()

    def call(self, name: str, **kwargs) -> dict:
        """按能力名调用。账号类能力没有 cookie 时直接报 auth 错，不发请求。"""
        from .capabilities import get
        cap = get(name)
        if cap.auth and not self.cookie:
            raise BiliError(f"能力 {name} 需要登录态（cookie 未配置）", kind="auth")
        return cap.run(self, **kwargs)

    # ───────────────────────── 体检 ─────────────────────────

    def doctor(self) -> dict:
        """检查 cookie / 登录态 / wbi 是否可用。"""
        out = {
            "platform": self.name,
            "backend": self.active_backend,
            "cookie_file": str(client.cookie_path()),
            "has_cookie": bool(self.cookie),
            "logged_in": False,
            "ok": False,
        }
        try:
            nav = client.nav_info(self.cookie)
            out["logged_in"] = bool(nav.get("isLogin"))
            out["user"] = nav.get("uname")
            out["level"] = (nav.get("level_info") or {}).get("current_level")
            out["wbi"] = bool(client.wbi_mix(self.cookie))
            out["ok"] = True
        except BiliError as e:
            out["error"] = str(e)
            out["kind"] = e.kind
        return out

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

    # ───────────────────────── 详情 ─────────────────────────

    def _view(self, target: str) -> dict:
        bvid = parse_bvid(target)
        data = get_json(f"{API}/x/web-interface/view?bvid={bvid}", self.cookie).get("data")
        if not data:
            raise BiliError(f"视频不存在或不可见：{bvid}", kind="not_found")
        return data

    def video(self, target: str) -> dict:
        """按 BV 号 / URL 取视频详情。"""
        d = self._view(target)
        st = d.get("stat") or {}
        return {
            "platform": self.name,
            "id": d["bvid"],
            "aid": d["aid"],
            "cid": d["cid"],
            "title": d["title"],
            "author": d.get("owner", {}).get("name"),
            "desc": d.get("desc", ""),
            "duration": d.get("duration", 0),
            "duration_hms": _ts(d.get("duration")),
            "pubdate": _bj_time(d.get("pubdate")),
            "url": f"https://www.bilibili.com/video/{d['bvid']}",
            "cover": d.get("pic"),
            "pages": [{"cid": p["cid"], "part": p["part"], "duration": p.get("duration")}
                      for p in d.get("pages", [])],
            "stats": {
                "view": st.get("view"), "danmaku": st.get("danmaku"), "reply": st.get("reply"),
                "favorite": st.get("favorite"), "coin": st.get("coin"),
                "share": st.get("share"), "like": st.get("like"),
            },
        }

    # ───────────────────────── 字幕 ─────────────────────────

    def _subtitle_once(self, bvid: str, cid: int) -> tuple[list | None, str | None]:
        """拉一次字幕。必须走 wbi 签名的 player/wbi/v2。

        ⚠️ 旧接口 x/player/v2 不带签名会返回**别的视频**的字幕（interest-radar 实测事故），
        所以这里只用签名接口，拿不到就是拿不到。
        """
        mix = wbi_mix(self.cookie)
        q = wbi_query({"bvid": bvid, "cid": cid}, mix)
        p = get_json(f"{API}/x/player/wbi/v2?{q}", self.cookie)
        subs = (((p.get("data") or {}).get("subtitle") or {}).get("subtitles")) or []
        subs = [s for s in subs if (s.get("subtitle_url") or "").strip()]
        if not subs:
            return None, None
        pick = next((s for s in subs if str(s.get("lan", "")).startswith("zh")), subs[0])
        url = pick.get("subtitle_url") or ""
        if url.startswith("//"):
            url = "https:" + url
        body = get_json(url, self.cookie).get("body") or []
        items = [{"from": b.get("from", 0), "to": b.get("to", 0),
                  "text": re.sub(r"\s+", " ", b.get("content", "")).strip()}
                 for b in body if b.get("content")]
        return items, pick.get("lan")

    def subtitles(self, target: str, cid: int | None = None,
                  max_chars: int | None = None) -> dict:
        """取字幕；没有字幕时兜底返回简介 + 热评，并明确标记不是字幕。"""
        d = self._view(target)
        bvid = d["bvid"]
        use_cid = cid or d["cid"]
        # 多P 时总时长是所有分P 之和，算语速要用「当前这一P」的时长
        page = next((p for p in d.get("pages", []) if p.get("cid") == use_cid), None)
        duration = (page or {}).get("duration") or d.get("duration") or 0

        items, lan = self._subtitle_once(bvid, use_cid)

        base = {"platform": self.name, "id": bvid, "cid": use_cid,
                "title": d["title"], "page_duration": duration,
                "duration": d.get("duration") or 0}

        if not items:
            return {**base, "available": False, "lang": None,
                    "fallback": {"type": "desc+comments", "desc": d.get("desc", ""),
                                 "comments": self.comments(bvid, limit=10)["items"]}}

        text = "".join(i["text"] for i in items)
        chars = len(text)
        rate = round(chars / duration, 2) if duration else 0
        suspect = bool(duration) and (rate > 15 or rate < 0.8)
        reason = None
        if suspect:
            # 语速不合理 → 再拉一次，若两次不一致即判定字幕不可信
            again, _ = self._subtitle_once(bvid, use_cid)
            if again != items:
                reason = f"语速异常 {rate} 字/秒，且两次结果不一致 —— 字幕不可信"

        return {
            **base,
            "available": True,
            "lang": lan,
            "count": len(items),
            "chars": chars,
            "rate": rate,
            "suspect": bool(reason),
            "suspect_reason": reason,
            "text": text[:max_chars] if max_chars else text,
            "truncated": bool(max_chars and chars > max_chars),
            "items": [{"from": i["from"], "to": i["to"], "ts": _ts(i["from"]),
                       "text": i["text"]} for i in items],
        }

    # ───────────────────────── 评论 ─────────────────────────

    def comments(self, target: str, limit: int = 20, sort: str = "hot") -> dict:
        """热评。sort: hot(按热度) / time(按时间)。"""
        d = self._view(target)
        aid = d["aid"]
        ps = max(1, min(limit, 49))
        order = 2 if sort == "hot" else 0
        url = f"{API}/x/v2/reply?type=1&oid={aid}&sort={order}&ps={ps}&nested=0"
        data = get_json(url, self.cookie).get("data") or {}
        items = []
        for r in (data.get("replies") or [])[:limit]:
            items.append({
                "user": (r.get("member") or {}).get("uname"),
                "like": r.get("like", 0),
                "content": (r.get("content") or {}).get("message", ""),
                "time": _bj_time(r.get("ctime")),
            })
        return {"platform": self.name, "id": d["bvid"], "sort": sort,
                "count": len(items), "items": items}