# -*- coding: utf-8 -*-
"""小黑盒（HeyBox）网页端请求签名：hkey / nonce / _time（纯标准库）。

移植自 heybox-api 的 signing.py（只保留匿名公开接口需要的 hkey 签名部分；
AES 的 _rnd v16 需要第三方库，且匿名接口实测不需要，故不引入）。
"""
from __future__ import annotations

import hashlib
import random
import time

_ALPHABET = "AB45STUVWZEFGJ6CH01D237IXYPQRKLMN89"
_KS = ["a", "b", "e", "g", "h", "i", "m", "n", "o", "p", "q", "r", "s", "t", "u", "w"]
# HM mapping: letter -> offset applied to timestamp (t)
_HM_OFFSETS = {
    "a": -1, "b": -2, "c": -3, "d": -4, "e": -5, "f": 0,
    "g": 1, "h": 2, "i": 3, "j": 4, "k": 5,
    "l": -1, "m": -2, "n": -3, "o": -4, "p": -5, "q": 0,
    "r": 1, "s": 2, "t": 3, "u": 4, "v": 5,
}


def _md5_hex(s: str) -> str:
    return hashlib.md5(s.encode("utf-8")).hexdigest()


def _bm(e: str, t: str, n: int) -> str:
    o = t[:n]
    return "".join(o[ord(ch) % len(o)] for ch in e)


def _fm(e: str, t: str) -> str:
    return "".join(t[ord(ch) % len(t)] for ch in e)


def _dse(arr: list[str]) -> str:
    out = []
    mx = max((len(x) for x in arr), default=0)
    for i in range(mx):
        for s in arr:
            if i < len(s):
                out.append(s[i])
    return "".join(out)


def _r8(e: int) -> int:
    return ((e << 1) ^ 27) & 0xFF if (e & 128) else ((e << 1) & 0xFF)


def _hc(e: int) -> int:
    return _r8(e) ^ e


def _if(e: int) -> int:
    return _hc(_r8(e))


def _zh(e: int) -> int:
    return _if(_hc(_r8(e)))


def _ag(e: int) -> int:
    return _zh(e) ^ _if(e) ^ _hc(e)


def _mse(e: list[int]) -> list[int]:
    t = [0, 0, 0, 0]
    t[0] = _ag(e[0]) ^ _zh(e[1]) ^ _if(e[2]) ^ _hc(e[3])
    t[1] = _hc(e[0]) ^ _ag(e[1]) ^ _zh(e[2]) ^ _if(e[3])
    t[2] = _if(e[0]) ^ _hc(e[1]) ^ _ag(e[2]) ^ _zh(e[3])
    t[3] = _zh(e[0]) ^ _if(e[1]) ^ _hc(e[2]) ^ _ag(e[3])
    e[0], e[1], e[2], e[3] = t[0], t[1], t[2], t[3]
    return e


def _tr(path: str, t_val: int, nonce: str) -> str:
    """按规范化路径、时间戳与 nonce 计算 hkey。"""
    segs = [s for s in path.split("/") if s]
    e = "/" + "/".join(segs) + "/"
    r = _ALPHABET
    o = _bm(str(t_val), r, -2)
    a = _fm(e, r)
    s = _fm(nonce, r)
    i = _dse([o, a, s])[:20]
    l = _md5_hex(i)
    tail = [ord(c) for c in l[-6:]]
    u = str(sum(_mse(tail)) % 100)
    if len(u) < 2:
        u = "0" + u
    c = _bm(l[:5], r, -4)
    return c + u


def _lm() -> str:
    """nonce 的浏览器指纹种子；服务端只把 nonce 当熵，用稳定占位即可。"""
    return "python-xhh-client/1.0"


def make_sign_params(pathname: str) -> dict[str, str]:
    """生成签名 query 参数：version、hkey、_time、nonce。"""
    ts = int(time.time())
    nonce_src = (str(ts) + str(int(time.time() * 1000)) + str(random.random())
                 + _lm() + _lm())
    nonce = _md5_hex(nonce_src).upper()
    hkey = _tr(pathname, ts + _HM_OFFSETS[_KS[3]], nonce)
    return {"version": "999.0.4", "hkey": hkey, "_time": str(ts), "nonce": nonce}
