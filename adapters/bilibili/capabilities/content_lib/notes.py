from __future__ import annotations
import json
import urllib.error
import urllib.parse
import urllib.request
from ... import client
from ...adapter import _bj_time, _clean, _ts
from ..spec import Capability, param
import json
from .common import PLATFORM, _to_int, _ensure_platform, _view, _search, _video, _subtitle, _comments, _pages


# ───────────────────────── 视频公开笔记 ─────────────────────────


def _cvid_num(raw) -> int | None:
    """'15160286' / 'cv15160286' → 15160286。"""
    s = str(raw or "").strip().lower()
    if s.startswith("cv"):
        s = s[2:]
    return _to_int(s)


def _quill_text(raw) -> str:
    """公开笔记正文是 Quill Delta 的 JSON 串，抽出纯文本（解析失败回退原文）。"""
    if not raw:
        return ""
    ops = raw
    if isinstance(raw, str):
        try:
            ops = json.loads(raw)
        except (TypeError, ValueError):
            return raw
    if isinstance(ops, dict):
        ops = ops.get("ops") or []
    if not isinstance(ops, list):
        return str(raw)
    parts = []
    for op in ops:
        if isinstance(op, dict) and isinstance(op.get("insert"), str):
            parts.append(op["insert"])
    return "".join(parts).strip()


def _aid_of(ad, target: str) -> tuple[str, int]:
    """BV 号 / 视频链接 → (bvid, aid)，aid 取自视频详情。"""
    bvid = client.parse_bvid(target)
    view = _view(ad, target)
    aid = _to_int(view.get("aid"))
    if not aid:
        raise client.BiliError(f"取不到 aid（视频不存在或不可见）：{target}", kind="not_found")
    return bvid, aid


def _note_item(n: dict) -> dict | None:
    if not isinstance(n, dict):
        return None
    author = n.get("author") or {}
    pub = n.get("pubtime")
    return {
        "cvid": _to_int(n.get("cvid")),
        "title": _clean(n.get("title")),
        "summary": _clean(n.get("summary")),
        "author": author.get("name"),
        "mid": _to_int(author.get("mid")),
        "likes": _to_int(n.get("likes")),
        "has_like": bool(n.get("has_like")),
        "published": _bj_time(pub) if pub else None,
        "url": n.get("web_url") or None,
    }


def _notes(ad, target: str, page: int = 1, page_size: int = 20) -> dict:
    """稿件的公开笔记列表（匿名可用）。"""
    bvid, aid = _aid_of(ad, target)
    pn = max(1, int(page or 1))
    ps = max(1, min(50, int(page_size or 20)))
    data = client.get_json(
        f"{client.API}/x/note/publish/list/archive?oid={aid}&oid_type=0&ps={ps}&pn={pn}",
        ad.cookie).get("data") or {}
    items = [x for x in (_note_item(n) for n in (data.get("list") or [])) if x]
    pg = data.get("page") if isinstance(data.get("page"), dict) else {}
    return {
        "platform": PLATFORM, "id": bvid, "aid": aid,
        "page": pn, "page_size": ps, "total": _to_int(pg.get("total")),
        "show_public_note": data.get("show_public_note"),
        "message": data.get("message"),
        "count": len(items), "items": items,
    }


def _note(ad, cvid) -> dict:
    """单篇公开笔记内容（Quill JSON 原文 + 纯文本）。"""
    cv = _cvid_num(cvid)
    if not cv:
        raise client.BiliError(f"cvid 无效：{cvid}", kind="not_found")
    data = client.get_json(
        f"{client.API}/x/note/publish/info?cvid={cv}", ad.cookie).get("data") or {}
    if not data:
        raise client.BiliError(f"公开笔记不存在或不可见：cvid={cv}", kind="not_found")
    author = data.get("author") or {}
    arc = data.get("arc") or {}
    return {
        "platform": PLATFORM,
        "cvid": _to_int(data.get("cvid")) or cv,
        "note_id": data.get("note_id"),
        "title": _clean(data.get("title")),
        "summary": _clean(data.get("summary")),
        "author": author.get("name"),
        "mid": _to_int(author.get("mid")),
        "aid": _to_int(arc.get("oid")),
        "video_title": arc.get("title"),
        "tags": data.get("tags") or [],
        "forbid_note_entrance": data.get("forbid_note_entrance"),
        "content": data.get("content") or "",
        "text": _quill_text(data.get("content")),
        "url": data.get("web_url") or None,
    }


def _note_forbid(ad, target: str) -> dict:
    """该稿件是否禁止笔记（匿名可用）。"""
    bvid, aid = _aid_of(ad, target)
    data = client.get_json(
        f"{client.API}/x/note/is_forbid?aid={aid}", ad.cookie).get("data") or {}
    return {
        "platform": PLATFORM, "id": bvid, "aid": aid,
        "forbid_note_entrance": bool(data.get("forbid_note_entrance")),
        "url": f"https://www.bilibili.com/video/{bvid}",
    }
