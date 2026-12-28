# -*- coding: utf-8 -*-
"""L1 站点结构能力：排行榜 / 热门 / 分区 / UP主信息与投稿 / 番剧影视 / 专栏 / 直播 / 公开收藏夹 / 关注数 / 动态 / 时间表 / 用户列表 / 直播取流。

全部只读；auth 一律 False —— cookie 传了就用（少踩风控），不传也尽量能出数据。
输出统一成「一眼能看懂」的形状：标题 / 作者 / 链接 / 计数 / 时间（北京时间）。
"""
from __future__ import annotations

import re
import time
from html import unescape
from urllib.parse import quote

from .. import client
from .spec import Capability, param

# 直播不在 api.bilibili.com 域上；番剧在 api.bilibili.com 但路径在 /pgc 下
LIVE_API = "https://api.live.bilibili.com"
PGC_PATH = "/pgc/view/web/season"

# 统一按北京时间（UTC+8）渲染，不依赖本机时区 —— 与 adapter.py 的 _bj_time 同款写法。
BJ_OFFSET = 8 * 3600

TAG_RE = re.compile(r"<[^>]+>")
BLOCK_RE = re.compile(r"(?i)<\s*(?:br|/p|/div|/h[1-6]|/li)\s*/?\s*>")
SPACE_RE = re.compile(r"[ \t\u3000]+")
BLANK_RE = re.compile(r"\n{3,}")

# 空间类接口的风控指纹参数：B站网页端每次请求都会带，缺了容易被 -352。
# 实测（匿名，2026-11）：acc/info 不带 → code=-352 风控校验失败；加上 → code=0。
_DM_PARAMS = {
    "dm_img_list": "[]",
    "dm_img_str": "V2ViR0wgMS4wIChPcGVuR0wgRVMgMi4wIENocm9taXVtKQ",
    "dm_cover_img_str": (
        "QU5HTEUgKE5WSURJQSwgTlZJRElBIEdlRm9yY2UgR1RYIDE2NTAgKE5WSURJQSBHZUZvcmNlIEdUWCAxNjUwKSk"
    ),
    "dm_img_inter": '{"ds":[],"wh":[0,0,0],"of":[0,0,0]}',
}

# 命中这些码就补指纹再试一次：-352/-412 风控、-799 频控、HTTP 412
_RISK_CODES = {-352, -412, -799, 412}

_LIVE_STATUS = {0: "未开播", 1: "直播中", 2: "轮播中"}

# 动态类型 → 中文短标签（不懂的类型原样回显）
_DYN_KIND = {
    "DYNAMIC_TYPE_AV": "视频",
    "DYNAMIC_TYPE_DRAW": "图文",
    "DYNAMIC_TYPE_WORD": "动态",
    "DYNAMIC_TYPE_ARTICLE": "专栏",
    "DYNAMIC_TYPE_FORWARD": "转发",
    "DYNAMIC_TYPE_LIVE_RCMD": "直播",
    "DYNAMIC_TYPE_PGC": "番剧",
    "DYNAMIC_TYPE_OPUS": "图文",
    "DYNAMIC_TYPE_COMMON_SQUARE": "分享",
    "DYNAMIC_TYPE_MUSIC": "音乐",
    "DYNAMIC_TYPE_COURSES": "课程",
    "DYNAMIC_TYPE_NONE": "动态",
}


# ───────────────────────── 渲染小工具 ─────────────────────────

def _bj_time(ts, fmt: str = "%Y-%m-%d %H:%M") -> str:
    """epoch 秒 → 北京时间字符串（用 gmtime+偏移，不调 localtime，跨平台确定）。"""
    return time.strftime(fmt, time.gmtime(int(ts or 0) + BJ_OFFSET))


def _time(ts, fmt: str = "%Y-%m-%d %H:%M"):
    """带空值保护：没有时间戳就返回 None，别渲染成 1970。"""
    if ts in (None, "", 0, "0"):
        return None
    try:
        return _bj_time(ts, fmt)
    except (TypeError, ValueError):
        return None


def _clip(text):
    """已经是「2024-06-22 20:00:00」这种北京时间字符串时，只留到分钟。

    B站没开播/没数据时会给「0000-00-00 00:00:00」这种占位串，统一当没有。
    """
    s = str(text or "").strip()
    if not s or s.startswith("0000"):
        return None
    return s[:16]


def _short(text, n) -> str | None:
    """超长截断并加省略号（动态正文/标题只给人看个大概）。"""
    s = str(text or "").strip()
    if not s:
        return None
    return s if len(s) <= n else s[: n - 1].rstrip() + "…"


def _fix_url(url):
    """动态里常给 「//www.bilibili.com/...」这种协议相对链接，补成 https。"""
    s = str(url or "").strip()
    if s.startswith("//"):
        return "https:" + s
    if s.startswith("http://"):
        return "https://" + s[len("http://"):]
    return s or None


def _clean(text) -> str:
    """去掉 HTML 标签（标题 / 简介里常带 <em> 之类）。"""
    return unescape(TAG_RE.sub("", str(text or ""))).strip()


def _dur(sec) -> str:
    """秒 → mm:ss（超过 1 小时给 h:mm:ss）。"""
    try:
        s = int(float(sec or 0))
    except (TypeError, ValueError):
        return ""
    h, m, rest = s // 3600, s % 3600 // 60, s % 60
    return f"{h}:{m:02d}:{rest:02d}" if h else f"{m:02d}:{rest:02d}"


def _num(v):
    """计数统一 int；拿不到就 None（别把字符串当数字算）。"""
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _video_item(v: dict) -> dict:
    """ranking / popular / newlist 三条接口的视频对象形状基本一致，统一成一样。"""
    st = v.get("stat") or {}
    owner = v.get("owner") or {}
    bv = v.get("bvid") or ""
    return {
        "id": bv,
        "aid": v.get("aid"),
        "title": _clean(v.get("title")),
        "author": owner.get("name"),
        "mid": owner.get("mid"),
        "url": f"https://www.bilibili.com/video/{bv}" if bv else v.get("short_link_v2"),
        "partition": v.get("tname"),
        "duration": _num(v.get("duration")),
        "duration_hms": _dur(v.get("duration")),
        "pubdate": _time(v.get("pubdate")),
        "stats": {
            "view": _num(st.get("view")),
            "danmaku": _num(st.get("danmaku")),
            "reply": _num(st.get("reply")),
            "favorite": _num(st.get("favorite")),
            "coin": _num(st.get("coin")),
            "share": _num(st.get("share")),
            "like": _num(st.get("like")),
        },
        "cover": v.get("pic"),
    }


# ───────────────────────── 排行榜 / 热门 ─────────────────────────

def _ranking(ad, rid=0, limit=50) -> dict:
    """全站 / 分区排行榜。rid=0 为全站；limit 截断条数。"""
    rid = int(rid or 0)
    data = client.get_json(
        f"{client.API}/x/web-interface/ranking/v2?rid={rid}&type=all", ad.cookie
    ).get("data") or {}
    raw = data.get("list") or []
    if not raw:
        raise client.BiliError(f"排行榜没有数据：rid={rid}（分区号可能不存在）", kind="not_found")
    items = [_video_item(v) for v in raw[: max(1, int(limit or 0))]]
    return {
        "platform": ad.name,
        "rid": rid,
        "count": len(items),
        "note": data.get("note"),
        "items": items,
    }


def _popular(ad, page=1, page_size=20) -> dict:
    """综合热门。"""
    page, page_size = int(page or 1), int(page_size or 20)
    data = client.get_json(
        f"{client.API}/x/web-interface/popular?pn={page}&ps={page_size}", ad.cookie
    ).get("data") or {}
    raw = data.get("list") or []
    if not raw:
        raise client.BiliError("热门列表为空（接口异常或分页越界）", kind="not_found")
    return {
        "platform": ad.name,
        "page": page,
        "page_size": page_size,
        "count": len(raw),
        "no_more": bool(data.get("no_more")),
        "items": [_video_item(v) for v in raw],
    }


# ───────────────────────── UP主 ─────────────────────────

def _space_wbi_get(path: str, params: dict, cookie: str) -> dict:
    """空间接口统一入口：先按最小参数打，被风控就补 dm_* 指纹再打一次。

    B站 space 系列对匿名请求很挑：不带 dm_* 指纹常常 -352 / HTTP 412。
    """
    url = f"{client.API}{path}"
    try:
        return client.wbi_get(url, params, cookie)
    except client.BiliError as e:
        # -101（账号未登录）也值得补指纹再试一次：部分 space 接口只认指纹不认登录态
        retryable = (e.code in _RISK_CODES or e.kind == "risk"
                     or (e.kind == "auth" and e.code in (-101, -400)))
        if not retryable:
            raise
    return client.wbi_get(url, {**params, **_DM_PARAMS}, cookie)


def _up_info(ad, mid) -> dict:
    """UP主名片（wbi 签名；data 就是 UP 主对象）。"""
    mid = int(mid)
    cookie = client.ensure_buvid(ad.cookie or "")
    d = _space_wbi_get("/x/space/wbi/acc/info", {"mid": mid}, cookie).get("data") or {}
    if not d:
        raise client.BiliError(f"UP主不存在或不可见：mid={mid}", kind="not_found")
    return {
        "platform": ad.name,
        "mid": _num(d.get("mid")) or mid,
        "name": d.get("name"),
        "sex": d.get("sex"),
        "sign": d.get("sign"),
        "level": _num(d.get("level")),
        "rank": _num(d.get("rank")),
        "face": d.get("face"),
        "jointime": _time(d.get("jointime"), "%Y-%m-%d"),
        "url": f"https://space.bilibili.com/{mid}",
    }


def _space_video(v: dict) -> dict:
    """space/wbi/arc/search 的 data.list.vlist 单项。"""
    bv = v.get("bvid") or ""
    return {
        "id": bv,
        "aid": v.get("aid"),
        "title": _clean(v.get("title")),
        "author": v.get("author"),
        "url": f"https://www.bilibili.com/video/{bv}" if bv else None,
        "duration": v.get("length"),
        "play": _num(v.get("play")),
        "danmaku": _num(v.get("video_review")),
        "comment": _num(v.get("comment")),
        "pubdate": _time(v.get("created")),
        "desc": _clean(v.get("description"))[:120],
        "cover": v.get("pic"),
    }


def _up_videos(ad, mid, page=1, page_size=20) -> dict:
    """UP主投稿列表（wbi 签名）。

    注意：data.list 是个对象 {slist, tlist, vlist}，真正的投稿在 data.list.vlist，
    总数在 data.page.count —— 别对 data.list 直接 len()。
    """
    mid, page, page_size = int(mid), int(page or 1), int(page_size or 20)
    cookie = client.ensure_buvid(ad.cookie or "")
    data = _space_wbi_get(
        "/x/space/wbi/arc/search",
        {"mid": mid, "pn": page, "ps": page_size, "order": "pubdate"},
        cookie,
    ).get("data") or {}
    if not data:
        raise client.BiliError(f"取不到投稿列表：mid={mid}", kind="not_found")
    lst = data.get("list")
    if isinstance(lst, dict):
        raw = lst.get("vlist") or []
    elif isinstance(lst, list):  # 老版本直接给数组，留着兼容
        raw = lst
    else:
        raw = []
    items = [_space_video(v) for v in raw if isinstance(v, dict)]
    author = raw[0].get("author") if raw and isinstance(raw[0], dict) else None
    return {
        "platform": ad.name,
        "mid": mid,
        "page": page,
        "page_size": page_size,
        "total": _num((data.get("page") or {}).get("count")),
        "count": len(items),
        "author": author,
        "url": f"https://space.bilibili.com/{mid}/video",
        "items": items,
    }


# ───────────────────────── 番剧 / 影视 ─────────────────────────

def _season(ad, season_id=None, ep_id=None) -> dict:
    """番剧 / 影视季信息。

    PGC 接口把数据放在 **result**（不是 data），这一点和 web-interface 系列不一样。
    season_id 与 ep_id 二选一即可。
    """
    if season_id:
        q, sid = f"season_id={int(season_id)}", int(season_id)
    elif ep_id:
        q, sid = f"ep_id={int(ep_id)}", None
    else:
        raise client.BiliError("season 需要 season_id 或 ep_id 之一", kind="api")

    resp = client.get_json(f"{client.API}{PGC_PATH}?{q}", ad.cookie)
    d = resp.get("result") or resp.get("data") or {}
    if not d:
        raise client.BiliError(f"番剧不存在或不可见：{q}", kind="not_found")

    eps = []
    for e in d.get("episodes") or []:
        eid = e.get("ep_id") or e.get("id")
        ms = _num(e.get("duration")) or 0
        eps.append({
            "ep_id": eid,
            "title": e.get("title"),
            "long_title": e.get("long_title"),
            "pubdate": _time(e.get("pub_time")),
            "duration": ms // 1000 if ms else None,
            "duration_hms": _dur(ms // 1000) if ms else None,
            "bvid": e.get("bvid"),
            "url": f"https://www.bilibili.com/bangumi/play/ep{eid}" if eid else None,
        })

    pub = d.get("publish") or {}
    stat = d.get("stat") or {}
    rating = d.get("rating") or {}
    up = d.get("up_info") or {}
    return {
        "platform": ad.name,
        "season_id": d.get("season_id") or sid,
        "title": d.get("season_title") or d.get("title"),
        "type": d.get("type"),
        "total": _num(d.get("total")),
        "status": (d.get("new_ep") or {}).get("desc"),
        "finished": bool(pub.get("is_finish")),
        "pub_time": _clip(pub.get("pub_time")),
        "rating": {"score": rating.get("score"), "count": _num(rating.get("count"))},
        "stats": {
            "view": _num(stat.get("views")),
            "danmaku": _num(stat.get("danmakus")),
            "favorite": _num(stat.get("favorites")),
            "coin": _num(stat.get("coins")),
            "like": _num(stat.get("likes")),
            "reply": _num(stat.get("reply")),
            "share": _num(stat.get("share")),
            "follow": stat.get("follow_text"),
        },
        "areas": [a.get("name") for a in (d.get("areas") or []) if isinstance(a, dict) and a.get("name")],
        "styles": [s.get("name") for s in (d.get("styles") or []) if isinstance(s, dict) and s.get("name")],
        "up": {"mid": up.get("mid"), "name": up.get("uname"), "avatar": up.get("avatar")},
        "url": _fix_url(d.get("link")) or (
            f"https://www.bilibili.com/bangumi/play/ss{sid}" if sid else None),
        "count": len(eps),
        "episodes": eps,
    }


# ───────────────────────── 动态 ─────────────────────────

def _dyn_item(it: dict) -> dict:
    """polymer 动态流单项 → 一个带标题/正文/链接/计数/时间的扁平对象。"""
    mods = it.get("modules") or {}
    author = mods.get("module_author") or {}
    stat = mods.get("module_stat") or {}
    body = mods.get("module_dynamic") or {}
    major = body.get("major") or {}
    desc = (body.get("desc") or {}).get("text") or ""
    kind = it.get("type") or ""
    did = it.get("id_str") or ""

    title, url, bvid, cover = None, None, None, None
    if major.get("archive"):
        a = major["archive"]
        title, bvid, url = a.get("title"), a.get("bvid"), a.get("jump_url")
    elif major.get("article"):
        a = major["article"]
        title = a.get("title")
        url = a.get("jump_url") or (
            f"https://www.bilibili.com/read/cv{a['id']}" if a.get("id") else None)
    elif major.get("opus"):
        o = major["opus"]
        title, url = o.get("title") or o.get("summary"), o.get("jump_url")
    elif major.get("live"):
        live = major["live"]
        title, url, cover = live.get("title"), live.get("jump_url"), live.get("cover")
    elif major.get("pgc"):
        pgc = major["pgc"]
        title, url = pgc.get("title"), pgc.get("jump_url")
    elif major.get("draw"):
        imgs = major["draw"].get("items") or []
        cover = imgs[0].get("src") if imgs and isinstance(imgs[0], dict) else None

    text = _clean(desc)
    out = {
        "id": did,
        "type": kind,
        "kind": _DYN_KIND.get(kind, kind or "动态"),
        "author": author.get("name"),
        "mid": _num(author.get("mid")),
        "time": _time(author.get("pub_ts")) or _clip(author.get("publish_time")),
        "title": _short(_clean(title), 60) if title else _short(text, 60),
        "text": _short(text, 140),
        "url": _fix_url(url) or f"https://t.bilibili.com/{did}",
        "stats": {
            "like": _num((stat.get("like") or {}).get("count")),
            "comment": _num((stat.get("comment") or {}).get("count")),
            "forward": _num((stat.get("forward") or {}).get("count")),
        },
    }
    if bvid:
        out["bvid"] = bvid
    if cover:
        out["cover"] = cover
    return out


def _dynamic(ad, mid, offset="", limit=20) -> dict:
    """UP主动态流（polymer web-dynamic）。

    必须带 buvid3：拿不到指纹（ensure_buvid 失败）就会 -352 风控。
    offset 传上一页返回的 offset 做翻页，空串 = 从头。
    """
    mid, limit = int(mid), int(limit or 20)
    cookie = client.ensure_buvid(ad.cookie or "")
    url = (f"{client.API}/x/polymer/web-dynamic/v1/feed/space?host_mid={mid}"
           f"&offset={quote(str(offset or ''), safe='')}&timezone_offset=-480")
    try:
        resp = client.get_json(url, cookie)
    except client.BiliError as e:
        if e.code in _RISK_CODES or e.kind == "risk":
            raise client.BiliError(
                f"动态接口被风控（code={e.code}）：补 buvid3 cookie 或换出口 IP 再试",
                code=e.code, kind="risk") from e
        raise
    data = resp.get("data") or {}
    items = [_dyn_item(it) for it in (data.get("items") or []) if isinstance(it, dict)]
    items = items[: max(1, limit)]
    return {
        "platform": ad.name,
        "mid": mid,
        "count": len(items),
        "has_more": bool(data.get("has_more")),
        "offset": data.get("offset") or "",
        "url": f"https://space.bilibili.com/{mid}/dynamic",
        "items": items,
    }


# ───────────────────────── 番剧时间表 / 排行榜 ─────────────────────────

_TIMELINE_TYPES = {1: "番剧", 2: "国创", 3: "电影", 4: "电视剧", 5: "纪录片", 6: "动画"}


def _bangumi_timeline(ad, types: int = 1, before: int = 3, after: int = 3) -> dict:
    """番剧时间表：按日期列出每天更新 / 开播的番剧（匿名可用）。"""
    t = _num(types) or 1
    b = max(0, min(10, _num(before) if before is not None else 3))
    a = max(0, min(10, _num(after) if after is not None else 3))
    resp = client.get_json(
        f"{client.API}/pgc/web/timeline?types={t}&before={b}&after={a}", ad.cookie)
    days_out, total = [], 0
    for d in resp.get("result") or []:
        if not isinstance(d, dict):
            continue
        eps = []
        for e in d.get("episodes") or []:
            if not isinstance(e, dict):
                continue
            ep_id = e.get("episode_id")
            eps.append({
                "episode_id": _num(ep_id),
                "season_id": _num(e.get("season_id")),
                "title": _clean(e.get("title")),
                "pub_index": e.get("pub_index"),
                "pub_time": e.get("pub_time"),
                "published_at": _time(e.get("pub_ts")),
                "cover": e.get("cover"),
                "url": (f"https://www.bilibili.com/bangumi/play/ep{ep_id}"
                        if ep_id else None),
            })
        total += len(eps)
        days_out.append({
            "date": d.get("date"),
            "date_ts": _num(d.get("date_ts")),
            "weekday": d.get("day_of_week"),
            "is_today": bool(d.get("is_today")),
            "count": len(eps),
            "episodes": eps,
        })
    return {
        "platform": ad.name, "types": t, "type_text": _TIMELINE_TYPES.get(t),
        "before": b, "after": a, "count": len(days_out),
        "episode_count": total, "days": days_out,
    }


def _bangumi_rank(ad, day: int = 3, season_type: int = 1, limit: int = 50) -> dict:
    """番剧排行榜（匿名可用）。"""
    d = _num(day) or 3
    st = _num(season_type) or 1
    lim = max(1, min(100, _num(limit) or 50))
    resp = client.get_json(
        f"{client.API}/pgc/season/rank/web/list?day={d}&season_type={st}", ad.cookie)
    lst = (resp.get("data") or {}).get("list") or []
    items = []
    for s in lst[:lim]:
        if not isinstance(s, dict):
            continue
        rating = s.get("rating")
        score = rating.get("score") if isinstance(rating, dict) else rating
        new_ep = s.get("new_ep")
        sid = s.get("season_id")
        items.append({
            "rank": _num(s.get("rank")),
            "season_id": _num(sid),
            "title": _clean(s.get("title")),
            "cover": s.get("cover"),
            "rating": score,
            "new_ep": (new_ep.get("desc") if isinstance(new_ep, dict) else new_ep),
            "desc": _clean(s.get("desc")),
            "badge": s.get("badge"),
            "stats": s.get("stat") or {},
            "url": _fix_url(s.get("url")) or (
                f"https://www.bilibili.com/bangumi/play/ss{sid}" if sid else None),
        })
    return {
        "platform": ad.name, "day": d, "season_type": st,
        "type_text": _TIMELINE_TYPES.get(st), "count": len(items), "items": items,
    }


# ───────────────────────── 用户专栏 / 收藏夹列表 ─────────────────────────

def _user_articles(ad, mid, page: int = 1, page_size: int = 20) -> dict:
    """UP主专栏 / 笔记列表（匿名可用）。"""
    m = _num(mid)
    if not m:
        raise client.BiliError(f"mid 无效：{mid}", kind="not_found")
    pn = max(1, _num(page) or 1)
    ps = max(1, min(50, _num(page_size) or 20))
    d = client.get_json(
        f"{client.API}/x/space/article?mid={m}&pn={pn}&ps={ps}", ad.cookie).get("data") or {}
    items = []
    for a in d.get("articles") or []:
        if not isinstance(a, dict):
            continue
        aid = _num(a.get("id"))
        author = a.get("author") or {}
        cat = a.get("category")
        items.append({
            "id": aid,
            "title": _clean(a.get("title")),
            "summary": _clean(a.get("summary")),
            "banner": a.get("banner_url"),
            "category": cat.get("name") if isinstance(cat, dict) else None,
            "author": author.get("name"),
            "mid": _num(author.get("mid")),
            "published_at": _time(a.get("pub_time") or a.get("publish_time") or a.get("ctime")),
            "url": f"https://www.bilibili.com/read/cv{aid}" if aid else None,
        })
    return {
        "platform": ad.name, "mid": m, "page": pn, "page_size": ps,
        "total": _num(d.get("count")), "count": len(items), "items": items,
    }


def _user_fav_folders(ad, up_mid, page: int = 1, page_size: int = 20) -> dict:
    """UP主公开收藏夹列表（匿名可用）。"""
    m = _num(up_mid)
    if not m:
        raise client.BiliError(f"up_mid 无效：{up_mid}", kind="not_found")
    pn = max(1, _num(page) or 1)
    ps = max(1, min(50, _num(page_size) or 20))
    d = client.get_json(
        f"{client.API}/x/v3/fav/folder/created/list?up_mid={m}&pn={pn}&ps={ps}",
        ad.cookie).get("data") or {}
    items = []
    for f in d.get("list") or []:
        if not isinstance(f, dict):
            continue
        fid = _num(f.get("id") or f.get("fid"))
        upper = f.get("upper") or {}
        items.append({
            "id": fid,
            "fid": _num(f.get("fid")),
            "title": _clean(f.get("title")),
            "owner": {"mid": _num(upper.get("mid")) or m, "name": upper.get("name")},
            "media_count": _num(f.get("media_count")),
            "intro": _clean(f.get("intro")),
            "cover": f.get("cover"),
            "is_top": bool(f.get("is_top")),
            "created_at": _time(f.get("ctime")),
            "updated_at": _time(f.get("mtime")),
            "url": (f"https://space.bilibili.com/{m}/favlist?fid={fid}" if fid else None),
        })
    return {
        "platform": ad.name, "mid": m, "page": pn, "page_size": ps,
        "total": _num(d.get("count")), "has_more": bool(d.get("has_more")),
        "count": len(items), "items": items,
    }


# ───────────────────────── 直播首页房间 ─────────────────────────


def _live_rooms(ad, limit: int = 20) -> dict:
    """直播首页房间列表（按分区聚合的推荐房间，匿名可用）。"""
    lim = max(1, min(50, _num(limit) or 20))
    d = client.get_json(
        f"{LIVE_API}/xlive/web-interface/v1/index/getList?platform=web",
        ad.cookie).get("data") or {}
    if not d:
        raise client.BiliError("直播首页列表为空", kind="not_found")
    sources = []
    for mod in d.get("room_list") or []:
        if isinstance(mod, dict):
            sources.extend(mod.get("list") or [])
    sources.extend(d.get("recommend_room_list") or [])
    items, seen = [], set()
    for r in sources:
        if not isinstance(r, dict):
            continue
        rid = _num(r.get("roomid"))
        if not rid or rid in seen:
            continue
        seen.add(rid)
        items.append({
            "room_id": rid,
            "title": _clean(r.get("title")),
            "uname": r.get("uname"),
            "cover": r.get("cover"),
            "online": _num(r.get("online")),
            "area": r.get("area_v2_name"),
            "parent_area": r.get("area_v2_parent_name"),
            "url": f"https://live.bilibili.com/{rid}",
        })
        if len(items) >= lim:
            break
    return {"platform": ad.name, "count": len(items), "items": items}


# ───────────────────────── 专栏排行 / 每周热门系列 / 首页推荐 ─────────────────────────

def _article_rank(ad, limit: int = 20) -> dict:
    """专栏排行榜（匿名可用）：接口无参数，返回当前整张榜单。"""
    lim = max(1, min(200, _num(limit) or 20))
    raw = client.get_json(f"{client.API}/x/article/rank/list", ad.cookie).get("data") or []
    if isinstance(raw, dict):
        raw = raw.get("list") or []
    if not raw:
        raise client.BiliError("专栏排行榜为空", kind="not_found")
    items = []
    for i, a in enumerate(raw[:lim], 1):
        if not isinstance(a, dict):
            continue
        aid = _num(a.get("id"))
        author = a.get("author") or {}
        cat = a.get("category") or {}
        stats = a.get("stats") or {}
        images = a.get("image_urls") or []
        items.append({
            "rank": i,
            "id": f"cv{aid}" if aid else None,
            "aid": aid,
            "title": _clean(a.get("title")),
            "summary": _short(_clean(a.get("summary")), 200),
            "author": author.get("name") if isinstance(author, dict) else None,
            "mid": _num(author.get("mid")) if isinstance(author, dict) else None,
            "category": cat.get("name") if isinstance(cat, dict) else None,
            "cover": a.get("banner_url") or (images[0] if images else None),
            "published_at": _time(a.get("publish_time") or a.get("ctime")),
            "words": _num(a.get("words")),
            "stats": {
                "view": _num(stats.get("view")),
                "like": _num(stats.get("like")),
                "coin": _num(stats.get("coin")),
                "favorite": _num(stats.get("favorite")),
                "reply": _num(stats.get("reply")),
                "share": _num(stats.get("share")),
            },
            "url": f"https://www.bilibili.com/read/cv{aid}" if aid else None,
        })
    return {
        "platform": ad.name, "total": len(raw), "count": len(items), "items": items,
    }


def _popular_series(ad, limit: int = 20) -> dict:
    """每周热门系列（每周必看）：按期数列出主题与期号（匿名可用）。"""
    lim = max(1, min(100, _num(limit) or 20))
    d = client.get_json(
        f"{client.API}/x/web-interface/popular/series/list", ad.cookie).get("data") or {}
    raw = d.get("list") or []
    if not raw:
        raise client.BiliError("每周热门系列列表为空", kind="not_found")
    items = []
    for s in raw[:lim]:
        if not isinstance(s, dict):
            continue
        num = _num(s.get("number"))
        items.append({
            "number": num,
            "name": _clean(s.get("name")),
            "subject": _clean(s.get("subject")),
            "status": _num(s.get("status")),
            "url": f"https://www.bilibili.com/v/popular/series?num={num}" if num else None,
        })
    return {
        "platform": ad.name, "total": len(raw), "count": len(items), "items": items,
    }


def _home_feed(ad, limit: int = 10) -> dict:
    """首页推荐流（匿名可用；每次返回会变化，只能当当下快照）。"""
    lim = max(1, min(30, _num(limit) or 10))
    d = client.get_json(
        f"{client.API}/x/web-interface/wbi/index/top/feed/rcmd"
        f"?ps={lim}&fresh_type=3&version=1", ad.cookie).get("data") or {}
    raw = d.get("item") or []
    if not raw:
        raise client.BiliError("首页推荐为空", kind="not_found")
    items = []
    for v in raw[:lim]:
        if not isinstance(v, dict):
            continue
        owner = v.get("owner") or {}
        st = v.get("stat") or {}
        bv = v.get("bvid") or ""
        reason = v.get("rcmd_reason")
        if isinstance(reason, dict):
            reason = reason.get("content") or reason.get("text")
        items.append({
            "id": bv or None,
            "aid": _num(v.get("id")),
            "title": _clean(v.get("title")),
            "author": owner.get("name"),
            "mid": _num(owner.get("mid")),
            "url": _fix_url(v.get("uri")) or (
                f"https://www.bilibili.com/video/{bv}" if bv else None),
            "cover": v.get("pic"),
            "duration": _num(v.get("duration")),
            "duration_hms": _dur(v.get("duration")),
            "pubdate": _time(v.get("pubdate")),
            "goto": v.get("goto"),
            "reason": _clean(reason) if reason else None,
            "stats": {
                "view": _num(st.get("view")),
                "like": _num(st.get("like")),
                "danmaku": _num(st.get("danmaku")),
                "vt": _num(st.get("vt")),
            },
        })
    return {"platform": ad.name, "count": len(items), "items": items}


CAPABILITIES: list[Capability] = [
    Capability(
        name="ranking",
        summary="排行榜：按分区看全站/分区热榜（rid=0 为全站）",
        handler=_ranking,
        params=(
            param("rid", int, default=0, help="分区号，0=全站"),
            param("limit", int, default=50, help="最多返回条数"),
        ),
        auth=False,
    ),
    Capability(
        name="popular",
        summary="综合热门：全站当前热门视频列表",
        handler=_popular,
        params=(
            param("page", int, default=1, help="页码"),
            param("page_size", int, default=20, help="每页条数"),
        ),
        auth=False,
    ),
    Capability(
        name="up_info",
        summary="UP主信息：昵称 / 签名 / 等级 / 头像 / 主页链接",
        handler=_up_info,
        params=(param("mid", int, required=True, help="UP主 mid"),),
        auth=False,
    ),
    Capability(
        name="up_videos",
        summary="UP主投稿：按发布时间倒序列出该UP主的视频",
        handler=_up_videos,
        params=(
            param("mid", int, required=True, help="UP主 mid"),
            param("page", int, default=1, help="页码"),
            param("page_size", int, default=20, help="每页条数"),
        ),
        auth=False,
    ),
    Capability(
        name="season",
        summary="番剧/影视季：简介、评分、播放数与分集列表",
        handler=_season,
        params=(
            param("season_id", int, help="番剧 ss 号（与 ep_id 二选一）"),
            param("ep_id", int, help="单集 ep 号（与 season_id 二选一）"),
        ),
        auth=False,
    ),
    Capability(
        name="dynamic",
        summary="UP主动态：最新动态（视频/图文/专栏/转发）与互动数",
        handler=_dynamic,
        params=(
            param("mid", int, required=True, help="UP主 mid"),
            param("offset", str, default="", help="翻页游标，空串=第一页"),
            param("limit", int, default=20, help="最多返回条数"),
        ),
        auth=False,
    ),
    Capability(
        name="bangumi_timeline",
        summary="番剧时间表：按日期列出每天更新与开播的番剧",
        handler=_bangumi_timeline,
        params=(
            param("types", int, default=1, help="1=番剧 2=国创 3=电影 4=电视剧 5=纪录片 6=动画"),
            param("before", int, default=3, help="往前看几天（0~10）"),
            param("after", int, default=3, help="往后看几天（0~10）"),
        ),
        auth=False,
    ),
    Capability(
        name="bangumi_rank",
        summary="番剧排行榜：按榜单周期与类型看排名、评分与新集",
        handler=_bangumi_rank,
        params=(
            param("day", int, default=3, help="榜单周期：1=日榜 3=三日榜 7=周榜"),
            param("season_type", int, default=1, help="1=番剧 2=国创 3=电影 4=电视剧 5=纪录片"),
            param("limit", int, default=50, help="最多返回条数（上限 100）"),
        ),
        auth=False,
    ),
    Capability(
        name="user_articles",
        summary="UP主专栏 / 笔记列表（标题 / 摘要 / 作者 / 链接）",
        handler=_user_articles,
        params=(
            param("mid", int, required=True, help="UP主 mid"),
            param("page", int, default=1, help="页码，从 1 开始"),
            param("page_size", int, default=20, help="每页条数（上限 50）"),
        ),
        auth=False,
    ),
    Capability(
        name="user_fav_folders",
        summary="UP主公开收藏夹列表（夹名 / 条目数 / 创建时间）",
        handler=_user_fav_folders,
        params=(
            param("up_mid", int, required=True, help="UP主 mid"),
            param("page", int, default=1, help="页码，从 1 开始"),
            param("page_size", int, default=20, help="每页条数（上限 50）"),
        ),
        auth=False,
    ),
    Capability(
        name="live_rooms",
        summary="直播首页房间列表（分区推荐、人气、区名）",
        handler=_live_rooms,
        params=(param("limit", int, default=20, help="最多返回条数（上限 50）"),),
        auth=False,
    ),
    Capability(
        name="article_rank",
        summary="专栏排行榜：按排名列出热门专栏（标题 / 作者 / 数据）",
        handler=_article_rank,
        params=(param("limit", int, default=20, help="最多返回条数（上限 200）"),),
        auth=False,
    ),
    Capability(
        name="popular_series",
        summary="每周热门系列：按周列出往期期号与主题",
        handler=_popular_series,
        params=(param("limit", int, default=20, help="最多返回条数（上限 100）"),),
        auth=False,
    ),
    Capability(
        name="home_feed",
        summary="首页推荐：当前首页推荐流的视频（每次结果不同）",
        handler=_home_feed,
        params=(param("limit", int, default=10, help="最多返回条数（上限 30）"),),
        auth=False,
    ),
]
