# -*- coding: utf-8 -*-
"""L1 内容取数能力：搜索 / 视频详情 / 分P / 字幕 / 评论 / 子评论 / 相关推荐 / 热搜 / 搜索联想 / 标签 / 合集系列 / 公开笔记。

分工：
  - search / video / subtitle / comments 的实现在 adapter.py，本模块只做能力契约包装，不复制实现；
  - pages / replies / related / hot_search / suggest / tags / collections / collection_items 在本模块直接用 client 取数；
  - 每个 handler 都返回带 "platform": "bilibili" 的 dict，出错统一抛 client.BiliError；
  - cookie 一律取 ad.cookie（BilibiliAdapter 已加载，支持构造时注入），不在这里 load_cookie。
"""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request

from .. import client
from ..adapter import _bj_time, _clean, _ts
from .spec import Capability, param

PLATFORM = "bilibili"


# ───────────────────────── 小工具 ─────────────────────────


def _to_int(val) -> int | None:
    """'1234' / 1234 → 1234；空值、布尔、非数字 → None。"""
    if val is None or val == "" or isinstance(val, bool):
        return None
    try:
        return int(str(val).strip())
    except (TypeError, ValueError):
        return None


def _ensure_platform(out: dict) -> dict:
    """能力返回体必须带 platform；适配器已经带上的就不覆盖。"""
    if isinstance(out, dict):
        out.setdefault("platform", PLATFORM)
    return out


def _view(ad, target: str) -> dict:
    """视频详情（走 adapter，避免和 adapter 里的归一化逻辑各写一套）。"""
    return ad.video(target) or {}


# ───────────────────────── 包装 adapter 的 4 个能力 ─────────────────────────


def _search(ad, keyword: str, page: int = 1, page_size: int = 20,
            order: str = "totalrank", limit: int = 20,
            search_type: str = "video") -> dict:
    """关键词搜索（实现在 adapter.search），支持视频 / 用户 / 直播 / 专栏 / 番剧 / 影视。"""
    return _ensure_platform(ad.search(keyword, page=page, page_size=page_size,
                                      order=order, limit=limit,
                                      search_type=search_type))


def _video(ad, target: str) -> dict:
    """视频详情（实现在 adapter.video）。"""
    return _ensure_platform(ad.video(target))


def _subtitle(ad, target: str, cid: int | None = None,
              max_chars: int | None = None) -> dict:
    """字幕（实现在 adapter.subtitles；无字幕时适配器自带简介+热评兜底）。"""
    return _ensure_platform(ad.subtitles(target, cid=cid, max_chars=max_chars))


def _comments(ad, target: str, limit: int = 20, sort: str = "hot") -> dict:
    """热评 / 最新评论（实现在 adapter.comments）。"""
    return _ensure_platform(ad.comments(target, limit=limit, sort=sort))


# ───────────────────────── 分P ─────────────────────────


def _pages(ad, target: str) -> dict:
    """分P 列表：cid / 标题 / 时长。cid 是播放、弹幕、字幕的唯一入口。"""
    v = _view(ad, target)
    items = []
    for i, p in enumerate(v.get("pages") or [], start=1):
        items.append({
            "index": i,
            "cid": _to_int(p.get("cid")),
            "part": p.get("part") or "",
            "duration": _to_int(p.get("duration")),
            "duration_hms": _ts(p.get("duration")),
        })
    if not items and _to_int(v.get("cid")):      # 兜底：pages 缺失时按单P 处理
        items = [{"index": 1, "cid": _to_int(v.get("cid")), "part": v.get("title") or "",
                  "duration": _to_int(v.get("duration")),
                  "duration_hms": _ts(v.get("duration"))}]
    return {"platform": PLATFORM, "id": v.get("id"), "aid": v.get("aid"),
            "count": len(items), "current": items[0]["cid"] if items else None,
            "items": items}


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


# ───────────────────────── 相关推荐 ─────────────────────────


def _related(ad, target: str, limit: int = 20) -> dict:
    """相关推荐视频。"""
    bvid = client.parse_bvid(target)
    data = client.get_json(
        f"{client.API}/x/web-interface/archive/related?bvid={bvid}", ad.cookie).get("data")
    if not isinstance(data, list) or not data:
        raise client.BiliError(f"没有相关推荐（视频不存在或接口异常）：{bvid}", kind="not_found")

    limit = max(0, _to_int(limit) or 20)
    items = []
    for v in data[:limit]:
        st = v.get("stat") or {}
        owner = v.get("owner") or {}
        pub = _to_int(v.get("pubdate"))
        items.append({
            "id": v.get("bvid"),
            "title": _clean(v.get("title")),
            "author": owner.get("name"),
            "url": f"https://www.bilibili.com/video/{v.get('bvid')}",
            "play": _to_int(st.get("view")),
            "danmaku": _to_int(st.get("danmaku")),
            "like": _to_int(st.get("like")),
            "duration": _to_int(v.get("duration")),
            "duration_hms": _ts(v.get("duration")),
            "pubdate": _bj_time(pub, "%Y-%m-%d") if pub else None,
        })
    return {"platform": PLATFORM, "id": bvid, "count": len(items), "items": items}


# ───────────────────────── 热搜 / 搜索联想 / 标签 ─────────────────────────


def _hot_search(ad, limit: int = 10) -> dict:
    """B站热搜榜。匿名可用，不依赖登录态。"""
    lim = max(1, min(50, int(limit or 10)))
    data = client.get_json(
        f"{client.API}/x/web-interface/search/square?limit={lim}", ad.cookie).get("data") or {}
    trending = data.get("trending") or {}
    rows = trending.get("list") or trending.get("top_list") or []
    items = []
    for it in rows[:lim]:
        kw = it.get("keyword")
        if not kw:
            continue
        items.append({
            "keyword": kw,
            "title": _clean(it.get("show_name") or kw),
            "heat_score": _to_int(it.get("heat_score")),
            "icon": it.get("icon") or None,
            "goto": it.get("goto") or None,
            "uri": it.get("uri") or None,
        })
    return {"platform": PLATFORM, "title": trending.get("title"),
            "trackid": trending.get("trackid"),
            "count": len(items), "items": items}


def _suggest(ad, keyword: str, limit: int = 10) -> dict:
    """搜索联想词。匿名可用，不依赖登录态。"""
    lim = max(1, min(20, int(limit or 10)))
    q = urllib.parse.urlencode({"term": keyword})
    resp = client.get_json(f"https://s.search.bilibili.com/main/suggest?{q}", ad.cookie)
    result = resp.get("result") or {}
    tags = result.get("tag") or []
    items = []
    for it in tags[:lim]:
        term = it.get("term") or it.get("value")
        if not term:
            continue
        items.append({
            "term": term,
            "value": it.get("value") or term,
            "name": _clean(it.get("name")) or term,
            "type": it.get("type") or None,
            "spid": it.get("spid"),
        })
    return {"platform": PLATFORM, "keyword": keyword,
            "count": len(items), "items": items}


def _tags(ad, target: str) -> dict:
    """视频标签列表：标签 id / 名称 / 分类 / 计数。匿名可用。"""
    bvid = client.parse_bvid(target)
    raw = client.get_json(
        f"{client.API}/x/tag/archive/tags?bvid={bvid}", ad.cookie).get("data") or []
    items = []
    for t in raw:
        cnt = t.get("count") or {}
        ctime = t.get("ctime")
        items.append({
            "id": _to_int(t.get("tag_id")),
            "name": _clean(t.get("tag_name")),
            "cover": t.get("cover") or None,
            "content": _clean(t.get("content")),
            "type": t.get("type"),
            "ctime": _bj_time(ctime, "%Y-%m-%d") if ctime else None,
            "count": {"view": _to_int(cnt.get("view")),
                      "use": _to_int(cnt.get("use")),
                      "atten": _to_int(cnt.get("atten"))},
            "likes": _to_int(t.get("likes")),
            "hates": _to_int(t.get("hates")),
            "is_atten": bool(t.get("is_atten")),
        })
    return {"platform": PLATFORM, "id": bvid, "count": len(items), "items": items}


# ───────────────────────── 合集 / 系列 ─────────────────────────


def _collection_entry(e: dict, kind: str, mid) -> dict | None:
    meta = e.get("meta") or {}
    cid = meta.get("season_id") if kind == "season" else meta.get("series_id")
    if not cid:
        return None
    return {
        "id": cid,
        "type": kind,
        "title": _clean(meta.get("title") or meta.get("name")),
        "cover": meta.get("cover") or None,
        "description": _clean(meta.get("description"))[:200],
        "total": _to_int(meta.get("total")),
        "mid": _to_int(meta.get("mid")) or _to_int(mid),
        "ptime": _bj_time(meta.get("ptime"), "%Y-%m-%d") if meta.get("ptime") else None,
        "url": f"https://space.bilibili.com/{mid}/lists/{cid}?type={kind}",
    }


def _collections(ad, mid: int, page: int = 1, page_size: int = 20,
                 limit: int = 20) -> dict:
    """UP主的合集 / 系列列表（匿名可用）。"""
    pn = max(1, int(page or 1))
    ps = max(1, min(50, int(page_size or 20)))
    lim = max(1, min(100, int(limit or 20)))
    q = urllib.parse.urlencode({"mid": mid, "page_num": pn, "page_size": ps})
    data = client.get_json(
        f"{client.API}/x/polymer/web-space/seasons_series_list?{q}", ad.cookie).get("data") or {}
    lists = data.get("items_lists") or {}
    pg = data.get("page") or {}
    items = []
    for kind, key in (("season", "seasons_list"), ("series", "series_list")):
        for e in lists.get(key) or []:
            row = _collection_entry(e, kind, mid)
            if row:
                items.append(row)
    if lim and len(items) > lim:
        items = items[:lim]
    return {"platform": PLATFORM, "mid": _to_int(mid), "page": pn, "page_size": ps,
            "total": _to_int(pg.get("total")),
            "count": len(items), "items": items}


def _collection_item(v: dict) -> dict | None:
    bv = v.get("bvid")
    if not bv:
        return None
    st = v.get("stat") or {}
    pub = v.get("pubdate") or 0
    return {
        "id": bv,
        "aid": v.get("aid"),
        "title": _clean(v.get("title")),
        "url": f"https://www.bilibili.com/video/{bv}",
        "cover": v.get("pic"),
        "duration": v.get("duration"),
        "pubdate": _bj_time(pub, "%Y-%m-%d") if pub else None,
        "stats": {"view": st.get("view"), "danmaku": st.get("danmaku")},
    }


def _collection_items(ad, mid: int, collection_id: int, kind: str = "season",
                      page: int = 1, page_size: int = 20) -> dict:
    """合集（season）/ 系列（series）里的视频列表（匿名可用）。"""
    k = str(kind or "season").strip().lower()
    if k in ("season", "seasons", "合集"):
        k = "season"
        q = urllib.parse.urlencode({
            "mid": mid, "season_id": collection_id, "sort_reverse": "false",
            "page_num": max(1, int(page or 1)),
            "page_size": max(1, min(50, int(page_size or 20))),
        })
        url = f"{client.API}/x/polymer/web-space/seasons_archives_list?{q}"
    elif k in ("series", "系列"):
        k = "series"
        q = urllib.parse.urlencode({
            "mid": mid, "series_id": collection_id, "only_normal": "true",
            "sort": "desc", "pn": max(1, int(page or 1)),
            "ps": max(1, min(50, int(page_size or 20))),
        })
        url = f"{client.API}/x/series/archives?{q}"
    else:
        raise client.BiliError(f"不支持的合集类型：{kind}（可选：season / series）", kind="api")
    pn = max(1, int(page or 1))
    ps = max(1, min(50, int(page_size or 20)))
    data = client.get_json(url, ad.cookie).get("data") or {}
    archives = data.get("archives") or []
    pg = data.get("page") or {}
    total = pg.get("total") if isinstance(pg, dict) else None
    if total is None:
        total = data.get("total")
    items = [row for row in (_collection_item(v) for v in archives) if row]
    return {"platform": PLATFORM, "mid": _to_int(mid), "kind": k,
            "collection_id": _to_int(collection_id), "page": pn, "page_size": ps,
            "total": _to_int(total), "count": len(items), "items": items}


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


# ───────────────────────── 能力注册表 ─────────────────────────

CAPABILITIES: list[Capability] = [
    Capability(
        name="search",
        summary="按关键词搜索，支持视频 / 用户 / 直播 / 专栏 / 番剧 / 影视，可排序翻页",
        handler=_search,
        params=(
            param("keyword", str, required=True, help="关键词"),
            param("search_type", str, default="video",
                  help="类型：video(视频) / user(用户) / live(直播综合) / live_room(直播间) / live_user(主播) / article(专栏) / bangumi(番剧) / movie(影视)"),
            param("page", int, default=1, help="页码，从 1 开始"),
            param("page_size", int, default=20, help="每页条数"),
            param("order", str, default="totalrank",
                  help="排序：totalrank(综合) / click(播放) / pubdate(最新) / dm(弹幕)，仅视频生效"),
            param("limit", int, default=20, help="最多返回条数"),
        ),
    ),
    Capability(
        name="video",
        summary="视频详情（标题/UP主/时长/统计/分P）",
        handler=_video,
        params=(param("target", str, required=True, help="BV 号或视频 URL"),),
    ),
    Capability(
        name="subtitle",
        summary="取字幕；没有字幕时兜底返回简介和热评",
        handler=_subtitle,
        params=(
            param("target", str, required=True, help="BV 号或视频 URL"),
            param("cid", int, default=None, help="分P 的 cid，默认第一P"),
            param("max_chars", int, default=None, help="正文最多返回多少字符"),
        ),
    ),
    Capability(
        name="comments",
        summary="取评论（热评或最新）",
        handler=_comments,
        params=(
            param("target", str, required=True, help="BV 号或视频 URL"),
            param("limit", int, default=20, help="最多返回条数"),
            param("sort", str, default="hot", help="排序：hot(热度) / time(时间)"),
        ),
    ),
    Capability(
        name="pages",
        summary="分P 列表（cid / 标题 / 时长）",
        handler=_pages,
        params=(param("target", str, required=True, help="BV 号或视频 URL"),),
    ),
    Capability(
        name="replies",
        summary="楼中楼子评论（不给 root 时自动挑一条有回复的热评）",
        handler=_replies,
        params=(
            param("target", str, required=True, help="BV 号或视频 URL"),
            param("root", int, default=None, help="主评论 rpid"),
            param("limit", int, default=20, help="最多返回条数"),
        ),
    ),
    Capability(
        name="related",
        summary="相关推荐视频",
        handler=_related,
        params=(
            param("target", str, required=True, help="BV 号或视频 URL"),
            param("limit", int, default=20, help="最多返回条数"),
        ),
    ),
    Capability(
        name="hot_search",
        summary="B站热搜榜（关键词 / 热度 / 跳转信息，匿名可用）",
        handler=_hot_search,
        params=(param("limit", int, default=10, help="最多返回条数"),),
    ),
    Capability(
        name="suggest",
        summary="搜索联想词（关键词补全候选，匿名可用）",
        handler=_suggest,
        params=(
            param("keyword", str, required=True, help="关键词"),
            param("limit", int, default=10, help="最多返回条数"),
        ),
    ),
    Capability(
        name="tags",
        summary="视频标签列表（标签名 / 分类 / 使用与关注计数）",
        handler=_tags,
        params=(param("target", str, required=True, help="BV 号或视频 URL"),),
    ),
    Capability(
        name="collections",
        summary="UP主的合集 / 系列列表",
        handler=_collections,
        params=(
            param("mid", int, required=True, help="UP主 mid"),
            param("page", int, default=1, help="页码，从 1 开始"),
            param("page_size", int, default=20, help="每页条数（上限 50）"),
            param("limit", int, default=20, help="最多返回条数"),
        ),
    ),
    Capability(
        name="collection_items",
        summary="合集 / 系列内的视频列表",
        handler=_collection_items,
        params=(
            param("mid", int, required=True, help="UP主 mid"),
            param("collection_id", int, required=True, help="合集 id 或系列 id"),
            param("kind", str, default="season", help="类型：season(合集) / series(系列)"),
            param("page", int, default=1, help="页码，从 1 开始"),
            param("page_size", int, default=20, help="每页条数（上限 50）"),
        ),
    ),
    Capability(
        name="notes",
        summary="稿件的公开笔记列表（标题 / 作者 / 点赞 / 链接，匿名可用）",
        handler=_notes,
        params=(
            param("target", str, required=True, help="BV 号或视频 URL"),
            param("page", int, default=1, help="页码，从 1 开始"),
            param("page_size", int, default=20, help="每页条数（上限 50）"),
        ),
    ),
    Capability(
        name="note",
        summary="单篇公开笔记内容（标题 / 作者 / 正文纯文本 / 标签）",
        handler=_note,
        params=(param("cvid", str, required=True, help="公开笔记 cvid（数字或 cv 号）"),),
    ),
    Capability(
        name="note_forbid",
        summary="稿件是否禁止添加笔记",
        handler=_note_forbid,
        params=(param("target", str, required=True, help="BV 号或视频 URL"),),
    ),
]
