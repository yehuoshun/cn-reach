# -*- coding: utf-8 -*-
"""小黑盒（HeyBox）请求层：匿名 hkey 签名 / 节流 / 错误归一化。

只用匿名即可访问的公开只读接口：不读取、不发送任何 cookie、token、设备指纹或登录态字段。
实测匿名接口不需要 _rnd v16 签名，所以这里不引入 AES 依赖（保持零第三方依赖）。
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request

from .signing import make_sign_params

API = "https://api.xiaoheihe.cn"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
REFERER = "https://www.xiaoheihe.cn/"

# 公共参数（匿名；不含 heybox_id / _rnd / 任何登录态字段）
BASE_PARAMS = {
    "os_type": "web",
    "app": "heybox",
    "client_type": "web",
    "x_app": "heybox_website",
    "x_client_type": "web",
    "x_os_type": "Windows",
    "x_client_version": "",
    "web_version": "3.0",
}

# 匿名接口对频率敏感：连续快发会返回 show_captcha。请求间至少间隔这么久（秒）。
MIN_INTERVAL = 0.8
_last_request = 0.0


class HeyBoxError(RuntimeError):
    """统一的适配器错误：带 kind，方便上层决定降级策略。"""

    def __init__(self, message: str, code: int | None = None, kind: str = "api"):
        super().__init__(message)
        self.code = code
        self.kind = kind  # api | risk | network | auth | not_found


def _throttle(min_interval: float | None = None) -> None:
    """请求节流：两次请求之间至少间隔 MIN_INTERVAL 秒。"""
    global _last_request
    interval = MIN_INTERVAL if min_interval is None else min_interval
    wait = interval - (time.monotonic() - _last_request)
    if wait > 0:
        time.sleep(wait)
    _last_request = time.monotonic()


def make_url(path: str, params: dict | None = None) -> str:
    """构造带签名的完整 URL（公共参数 + 业务参数 + hkey / _time / nonce）。"""
    if not path.startswith("/"):
        path = "/" + path
    sign = make_sign_params(path)
    query: dict = dict(BASE_PARAMS)
    query["version"] = sign["version"]
    for k, v in (params or {}).items():
        if v is not None:
            query[k] = v
    query["hkey"] = sign["hkey"]
    query["_time"] = sign["_time"]
    query["nonce"] = sign["nonce"]
    return f"{API}{path}?{urllib.parse.urlencode(query)}"


def _request(url: str, timeout: int = 15, tries: int = 3) -> dict:
    """GET 并解析 JSON，按错误类型脸谱化处理（网络 / 5xx 才重试）。"""
    last = "unknown"
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": UA,
                "Accept": "application/json, text/plain, */*",
                "Accept-Language": "zh-CN,zh;q=0.9",
                "Origin": "https://www.xiaoheihe.cn",
                "Referer": REFERER,
            })
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as e:
            if e.code == 429:
                wait = min(30 * (i + 1), 300)
                time.sleep(wait)
                last = "HTTP 429"
                continue
            if e.code in (500, 502, 503, 504):
                last = f"HTTP {e.code}"
                time.sleep(min(1.5 * (2 ** i), 60))
                continue
            kind = "not_found" if e.code == 404 else "network"
            raise HeyBoxError(f"HTTP {e.code}", code=e.code, kind=kind) from e
        except Exception as e:  # noqa: BLE001 —— 网络层什么都可能抛
            last = f"{type(e).__name__}: {e}"
            time.sleep(min(1.5 * (2 ** i), 60))
            continue

        if not raw.strip():
            raise HeyBoxError("空响应", kind="api")
        try:
            return json.loads(raw)
        except ValueError as e:
            raise HeyBoxError(f"非 JSON 响应：{raw[:120]}", kind="api") from e
    raise HeyBoxError(f"请求失败（{last}）", kind="network")


def _unwrap(payload, path: str = ""):
    """把 {"status","msg","result"} 外壳拆成 result，并按 status 归一化错误。"""
    if not isinstance(payload, dict):
        return payload
    status = payload.get("status")
    if status is None:
        return payload
    msg = payload.get("msg") or ""
    if status == "ok":
        result = payload.get("result")
        return {} if result is None else result
    if status == "show_captcha":
        raise HeyBoxError(
            "触发验证码风控（匿名频率过高，或该接口需要登录态），请降低频率或稍后再试",
            kind="risk",
        )
    if status in ("login", "relogin", "expired"):
        raise HeyBoxError(f"该接口需要登录态：{msg or status}", kind="auth")
    if status == "failed":
        raise HeyBoxError(f"接口返回失败：{msg or status}", kind="api")
    raise HeyBoxError(f"接口返回 status={status} msg={msg}", kind="api")


def get_result(path: str, params: dict | None = None, timeout: int = 15,
               tries: int = 3):
    """签名 GET + 节流 + 拆 result 外壳；失败统一抛 HeyBoxError。"""
    _throttle()
    return _unwrap(_request(make_url(path, params), timeout=timeout, tries=tries))
