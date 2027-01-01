# -*- coding: utf-8 -*-
"""cn-reach 统一 CLI —— 多平台能力路由。

用法:
  cn-reach platforms
  cn-reach list [platform]                        # 不带平台 → 列出所有平台能力
  cn-reach doctor [platform]                      # 不带平台 → 体检所有平台
  cn-reach <platform> <capability> [位置参数] [--参数 值]
  cn-reach <platform> list | doctor | login
  cn-reach <capability> [位置参数] [--参数 值]     # 旧写法：默认 bilibili
  cn-reach login [参数]                            # 旧写法：B站扫码登录

输出 JSON（stdout）。错误走 stderr：适配器错误 → 退出码 2；
doctor 体检不通过 → 退出码 3；login 缺可选依赖 → 退出码 4（由 login 模块决定）。
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from importlib import import_module

from adapters import REGISTRY, get_adapter, list_adapters

RESERVED = ("list", "doctor", "login")


def _force_utf8() -> None:
    """Windows 上 stdout 重定向到管道/文件时默认走本地编码（如 cp936），中文会炸；
    统一改 UTF-8（Python 3.7+）。"""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if callable(reconfigure):
            try:
                reconfigure(encoding="utf-8")
            except Exception:  # noqa: BLE001 —— 重定向场景下失败就保持原样
                pass


def _dump(obj) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=2, default=str))


def _silence_broken_pipe() -> None:
    """下游关闭管道后把 stdout 指到 devnull，避免解释器退出时再报一次 BrokenPipeError。"""
    try:
        devnull = os.open(os.devnull, os.O_WRONLY)
        os.dup2(devnull, sys.stdout.fileno())
    except (OSError, ValueError):
        pass


def _package(platform: str) -> str:
    """适配器模块的包路径（adapters.<platform>.adapter:Class → adapters.<platform>）。"""
    return REGISTRY[platform].split(":", 1)[0].rsplit(".", 1)[0]


def _cap_table(platform: str) -> dict:
    """该平台的能力表 {名字: Capability}。延迟导入，避免仅看 help 就拉起整条链路。"""
    return import_module(f"{_package(platform)}.capabilities").CAPABILITIES


def _catalog(platform: str) -> list[dict]:
    """该平台能力清单，每行加 platform 字段方便调用方分辨。"""
    rows = import_module(f"{_package(platform)}.capabilities").catalog()
    return [{**row, "platform": platform} for row in rows]


def _resolve(caps: dict, name: str):
    """按名字找能力。查不到时允许「单复数 / 前后缀」唯一匹配（subtitle → subtitles），
    保证 README 里更早的写法不用改；命中多个则算未知，老老实实报错。"""
    if name in caps:
        return caps[name]
    hits = [cap for cname, cap in caps.items()
            if cname.startswith(name) or name.startswith(cname)]
    return hits[0] if len(hits) == 1 else None


def _flag(prm) -> str:
    return "--" + prm.name.replace("_", "-")


def _cap_parser(platform: str, cap) -> argparse.ArgumentParser:
    """按能力的参数声明生成 argparse。"""
    p = argparse.ArgumentParser(prog=f"cn-reach {platform} {cap.name}", description=cap.summary)
    # 必填参数 → 位置参数（旧写法：search "关键词" / video BV号）
    for prm in cap.params:
        if prm.required:
            p.add_argument(f"_pos_{prm.name}", metavar=prm.name, nargs="?",
                           default=None, type=prm.type,
                           help=f"{prm.help or prm.name}（必填）")
    # 所有参数都再给一份 --名字 形式
    for prm in cap.params:
        if prm.type is bool:
            p.add_argument(_flag(prm), dest=prm.name, action="store_true",
                           default=None, help=prm.help or prm.name)
        else:
            p.add_argument(_flag(prm), dest=prm.name, metavar=prm.name.upper(),
                           type=prm.type, default=None, help=prm.help or prm.name)
    return p


def _collect(cap, ns) -> dict:
    """把 argparse 结果收成 handler 的 kwargs；未传的不塞，让 bind() 走默认值校验。"""
    out = {}
    for prm in cap.params:
        val = getattr(ns, prm.name, None)
        if val is None and prm.required:
            val = getattr(ns, f"_pos_{prm.name}", None)
        if val is not None:
            out[prm.name] = val
    return out


def _missing_required(cap, kwargs: dict) -> list:
    """必填参数是否漏传 —— 在构造 adapter、发请求之前就拦下来。"""
    return [p.name for p in cap.params if p.required and p.name not in kwargs]


def _unknown_platform(platform: str) -> int:
    print(f"未知平台：{platform}（可用：{', '.join(list_adapters())}）", file=sys.stderr)
    return 2


def _platforms() -> list[dict]:
    rows = []
    for platform in list_adapters():
        ad = get_adapter(platform)
        rows.append({
            "name": platform,
            "title": getattr(ad, "title", platform),
            "capabilities": len(_cap_table(platform)),
            "backends": list(getattr(ad, "backends", []) or []),
            "active_backend": getattr(ad, "active_backend", None),
        })
    return rows


def _doctor(platform: str) -> int:
    if platform not in REGISTRY:
        return _unknown_platform(platform)
    out = get_adapter(platform).doctor()
    _dump(out)
    return 0 if out.get("ok") else 3


def _login(platform: str, argv: list[str]) -> int:
    if platform not in REGISTRY:
        return _unknown_platform(platform)
    try:
        mod = import_module(f"adapters.{platform}.login")
    except ModuleNotFoundError:
        print(f"[usage] 平台 {platform} 不支持登录（仅凭据型平台提供）", file=sys.stderr)
        return 2
    main_fn = getattr(mod, "main", None)
    if not callable(main_fn):
        print(f"[usage] 平台 {platform} 的登录模块没有 main()", file=sys.stderr)
        return 2
    return main_fn(argv)


def _run_capability(platform: str, name: str, argv: list[str]) -> int:
    caps = _cap_table(platform)
    cap = _resolve(caps, name)
    if cap is None:
        print(f"未知子命令：{name}", file=sys.stderr)
        print(f"可用子命令：{', '.join(RESERVED + tuple(sorted(caps)))}", file=sys.stderr)
        return 2
    parser = _cap_parser(platform, cap)
    ns = parser.parse_args(argv)
    kwargs = _collect(cap, ns)
    missing = _missing_required(cap, kwargs)
    if missing:
        print(f"[usage] 缺少必填参数：{', '.join(missing)}", file=sys.stderr)
        parser.print_usage(sys.stderr)
        return 2
    try:
        out = get_adapter(platform).call(cap.name, **kwargs)
    except ValueError as e:
        print(f"[usage] {e}", file=sys.stderr)
        return 2
    except Exception as e:  # noqa: BLE001 —— 平台错误带 kind，统一按退出码 2 处理
        kind = getattr(e, "kind", None)
        if kind:
            print(f"[{kind}] {e}", file=sys.stderr)
        else:
            print(f"[error] {e}", file=sys.stderr)
        return 2
    _dump(out)
    return 0


def _print_help() -> None:
    print("用法: cn-reach [平台] <子命令> [参数]")
    print()
    print(f"平台: {', '.join(list_adapters())}")
    print()
    print("子命令:")
    print("  platforms                 列出全部平台（标题 / 能力数 / 后端）")
    print("  list [platform]           列出能力（不传平台 → 所有平台的能力）")
    print("  doctor [platform]         体检（不传平台 → 所有平台，任一不通过退出码 3）")
    print("  login                     扫码登录（仅 bilibili；二维码落到 tmp/）")
    print("  <能力名>                  调用能力")
    print()
    print("平台写法:")
    print("  cn-reach <platform> <能力名> [位置参数] [--参数 值]")
    print("  cn-reach <platform> list | doctor | login")
    print("  不写平台时旧写法默认 bilibili：cn-reach <能力名> [参数]")
    print()
    print("必填参数当位置参数传，可选参数用 --名字 值（page_size 写作 --page-size）。")
    print('例: cn-reach bilibili search "关键词" --limit 5 --order pubdate')
    print('    cn-reach heybox search "黑神话" --search-type link')
    print("    cn-reach heybox game 2358720")


def _run(argv: list[str] | None) -> int:
    _force_utf8()
    argv = list(sys.argv[1:] if argv is None else argv)

    if not argv or argv[0] in ("-h", "--help", "help"):
        _print_help()
        return 0

    cmd, rest = argv[0], argv[1:]

    if cmd == "platforms":
        _dump(_platforms())
        return 0

    if cmd == "list":
        if rest:
            platform = rest[0]
            if platform not in REGISTRY:
                return _unknown_platform(platform)
            _dump(_catalog(platform))
            return 0
        rows = []
        for platform in list_adapters():
            rows.extend(_catalog(platform))
        _dump(rows)
        return 0

    if cmd == "doctor":
        if rest:
            return _doctor(rest[0])
        results = [get_adapter(p).doctor() for p in list_adapters()]
        ok = all(bool(r.get("ok")) for r in results)
        _dump({"ok": ok, "platforms": results})
        return 0 if ok else 3

    if cmd == "login":
        return _login("bilibili", rest)

    if cmd in REGISTRY:
        platform = cmd
        if not rest:
            print(f"[usage] 缺少子命令：cn-reach {platform} <能力名|list|doctor|login>",
                  file=sys.stderr)
            return 2
        sub, subrest = rest[0], rest[1:]
        if sub == "list":
            _dump(_catalog(platform))
            return 0
        if sub == "doctor":
            return _doctor(platform)
        if sub == "login":
            return _login(platform, subrest)
        return _run_capability(platform, sub, subrest)

    # 旧写法：cn-reach <能力名> ... 默认走 bilibili
    return _run_capability("bilibili", cmd, rest)


def main(argv: list[str] | None = None) -> int:
    try:
        return _run(argv)
    except BrokenPipeError:
        # 下游管道提前关闭（如 | head / | jq）：安静退出，不把堆栈打到 stderr
        _silence_broken_pipe()
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
