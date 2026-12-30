from __future__ import annotations
import re
import time
import urllib.parse
from .. import client
from ..client import API, BiliError, get_json, parse_bvid, wbi_mix, wbi_query
from ..client import API, BiliError, parse_bvid
from .common import TAG_RE, BJ_OFFSET, _clean, _ts, _bj_time, get_json


class MediaMixin:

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
