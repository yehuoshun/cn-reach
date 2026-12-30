from __future__ import annotations
import re
import time
import urllib.parse
from .. import client
from ..client import API, BiliError, get_json, parse_bvid, wbi_mix, wbi_query
from .. import client
from ..client import BiliError
from .common import TAG_RE, BJ_OFFSET, _clean, _ts, _bj_time, get_json


class CoreMixin:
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
