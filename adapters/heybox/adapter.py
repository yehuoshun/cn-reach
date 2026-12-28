# -*- coding: utf-8 -*-
"""小黑盒（HeyBox）适配器：匿名只读能力路由。

只使用匿名即可访问的公开只读接口：不读取、不发送任何 cookie / token /
设备指纹 / 登录态字段，也不提供任何写能力。
"""
from __future__ import annotations

from . import client
from .client import HeyBoxError


class HeyBoxAdapter:
    name = "heybox"
    title = "小黑盒 / HeyBox"
    backends = ["anonymous-web-api"]
    active_backend = "anonymous-web-api"

    # ───────────────────────── 能力注册表 ─────────────────────────

    def capabilities(self) -> list[dict]:
        """列出全部能力（名字 / 说明 / 是否需要登录态 / 参数），不含端点细节。"""
        from .capabilities import catalog
        return catalog()

    def call(self, name: str, **kwargs) -> dict:
        """按能力名调用；项目内能力全部 auth=False，不发送任何登录态字段。"""
        from .capabilities import get
        cap = get(name)
        if cap.auth:
            raise HeyBoxError(
                f"能力 {name} 需要登录态，本适配器不提供登录态能力", kind="auth")
        return cap.run(self, **kwargs)

    # ───────────────────────── 体检 ─────────────────────────

    def doctor(self) -> dict:
        """用一次匿名只读请求确认签名链路与接口可用。"""
        out = {
            "platform": self.name,
            "backend": self.active_backend,
            "anonymous": True,
            "ok": False,
        }
        try:
            client.get_result("/bbs/app/topic/categories")
            out["ok"] = True
        except HeyBoxError as e:
            out["error"] = str(e)
            out["kind"] = e.kind
        return out
