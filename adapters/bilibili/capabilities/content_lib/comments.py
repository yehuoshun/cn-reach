from __future__ import annotations
import json
import urllib.error
import urllib.parse
import urllib.request
from ... import client
from ...adapter import _bj_time, _clean, _ts
from ..spec import Capability, param
from .common import PLATFORM, _to_int, _ensure_platform, _view, _search, _video, _subtitle, _comments, _pages


# ───────────────────────── 评论 / 子评论 ─────────────────────────


def _reply_item(r: dict) -> dict:
    """单条评论归一（主评论和楼中楼字段一致）。"""
    c = r.get("content") or {}
    m = r.get("member") or {}
    return {
        "rpid": r.get("rpid"),
        "user": m.get("uname"),
        "mid": _to_int(r.get("mid")),
        "like": _to_int(r.get("like")) or 0,
        "reply_count": _to_int(r.get("rcount")) or 0,
        "content": c.get("message", ""),
        "time": _bj_time(r.get("ctime")),
        "parent": r.get("parent"),
        "root": r.get("root"),
    }


def _replies(ad, target: str, root: int | None = None, limit: int = 20) -> dict:
    """楼中楼子评论。root 不传时自动挑一条有回复的热评展开。"""
    v = _view(ad, target)
    aid = _to_int(v.get("aid"))
    bvid = v.get("id")
    if not aid:
        raise client.BiliError(f"取不到 aid：{target}", kind="not_found")
    root_id = _to_int(root)
    picked = None
    if not root_id:
        data = client.get_json(
            f"{client.API}/x/v2/reply?type=1&oid={aid}&sort=2&ps=20&nested=0&pn=1",
            ad.cookie).get("data") or {}
        cands = data.get("replies") or []
        cands = [c for c in cands if (_to_int(c.get("rcount")) or 0) > 0] or cands
        if not cands:
            raise client.BiliError(f"评论区为空，没有楼中楼可展开：{bvid}", kind="not_found")
        picked = cands[0]
        root_id = _to_int(picked.get("rpid"))
        if not root_id:
            raise client.BiliError(f"没取到主评论 rpid：{bvid}", kind="not_found")

    limit = max(1, _to_int(limit) or 20)
    items: list[dict] = []
    page_no, total = 1, None
    while len(items) < limit and page_no <= 5:
        url = (f"{client.API}/x/v2/reply/reply?type=1&oid={aid}&root={root_id}"
               f"&ps=20&pn={page_no}")
        d = client.get_json(url, ad.cookie).get("data") or {}
        batch = d.get("replies") or []
        if not batch:
            break
        for r in batch:
            if len(items) >= limit:
                break
            items.append(_reply_item(r))
        total = _to_int((d.get("page") or {}).get("count")) or total
        if total is not None and len(items) >= total:
            break
        page_no += 1

    out = {"platform": PLATFORM, "id": bvid, "aid": aid, "root": root_id,
           "total": total, "count": len(items), "items": items}
    if picked is not None:
        out["root_comment"] = _reply_item(picked)
    return out
