# -*- coding: utf-8 -*-
"""统一 CLI 测试：平台路由 / 能力分发 / doctor 汇总 / 兼容旧写法（全离线）。"""
from __future__ import annotations

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from adapters import cli
from adapters.bilibili.capabilities import CAPABILITIES as BILI_CAPS
from adapters.heybox.capabilities import CAPABILITIES as HEYBOX_CAPS
from adapters.heybox.client import HeyBoxError


class _FakeAdapter:
    def __init__(self, platform, doctor_out=None, call_out=None, call_error=None):
        self.name = platform
        self.title = platform.title()
        self.backends = ["fake"]
        self.active_backend = "fake"
        self._doctor = doctor_out or {"platform": platform, "ok": True}
        self._call_out = call_out if call_out is not None else {"platform": platform, "items": []}
        self._call_error = call_error
        self.calls = []

    def doctor(self):
        return self._doctor

    def call(self, name, **kwargs):
        self.calls.append((name, kwargs))
        if self._call_error is not None:
            raise self._call_error
        return self._call_out


class CliTest(unittest.TestCase):
    def _run(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            rc = cli.main(argv)
        return rc, out.getvalue(), err.getvalue()

    def test_platforms(self):
        fake = {"bilibili": _FakeAdapter("bilibili"), "heybox": _FakeAdapter("heybox")}
        with mock.patch.object(cli, "get_adapter", side_effect=lambda p: fake[p]), \
             mock.patch.object(cli, "list_adapters", return_value=["bilibili", "heybox"]):
            rc, out, _ = self._run(["platforms"])
        self.assertEqual(rc, 0)
        rows = json.loads(out)
        self.assertEqual([r["name"] for r in rows], ["bilibili", "heybox"])
        self.assertEqual(rows[0]["capabilities"], len(BILI_CAPS))
        self.assertEqual(rows[1]["capabilities"], len(HEYBOX_CAPS))
        self.assertEqual(rows[1]["active_backend"], "fake")

    def test_list_all_and_per_platform(self):
        rc, out, _ = self._run(["list"])
        self.assertEqual(rc, 0)
        rows = json.loads(out)
        self.assertEqual(len(rows), len(BILI_CAPS) + len(HEYBOX_CAPS))
        self.assertEqual({r["platform"] for r in rows}, {"bilibili", "heybox"})
        for r in rows:
            self.assertIn("platform", r)
            self.assertIn("params", r)
        self.assertEqual(sum(1 for r in rows if r["name"] == "search"), 2)

        rc, out, _ = self._run(["list", "heybox"])
        self.assertEqual(rc, 0)
        rows = json.loads(out)
        self.assertEqual(len(rows), len(HEYBOX_CAPS))
        self.assertTrue(all(r["platform"] == "heybox" for r in rows))

    def test_list_unknown_platform_exits_2(self):
        rc, _, err = self._run(["list", "nope"])
        self.assertEqual(rc, 2)
        self.assertIn("未知平台", err)

    def test_platform_capability_dispatch(self):
        fake = _FakeAdapter("heybox", call_out={"platform": "heybox", "items": [1]})
        with mock.patch.object(cli, "get_adapter", return_value=fake):
            rc, out, _ = self._run(["heybox", "search", "黑神话", "--search-type", "link",
                                    "--limit", "5"])
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(out), {"platform": "heybox", "items": [1]})
        self.assertEqual(fake.calls, [("search", {"keyword": "黑神话", "search_type": "link",
                                                  "limit": 5})])

    def test_legacy_capability_defaults_to_bilibili(self):
        fake = _FakeAdapter("bilibili")
        with mock.patch.object(cli, "get_adapter", return_value=fake):
            rc, _, _ = self._run(["search", "原神", "--limit", "5"])
        self.assertEqual(rc, 0)
        self.assertEqual(fake.calls, [("search", {"keyword": "原神", "limit": 5})])

    def test_platform_list_and_doctor(self):
        fake = _FakeAdapter("heybox", doctor_out={"platform": "heybox", "ok": False})
        with mock.patch.object(cli, "get_adapter", return_value=fake):
            rc, out, _ = self._run(["heybox", "list"])
            self.assertEqual(rc, 0)
            self.assertEqual(len(json.loads(out)), len(HEYBOX_CAPS))
            rc, out, _ = self._run(["heybox", "doctor"])
        self.assertEqual(rc, 3)
        self.assertFalse(json.loads(out)["ok"])

    def test_doctor_all(self):
        ok = _FakeAdapter("bilibili", doctor_out={"platform": "bilibili", "ok": True})
        bad = _FakeAdapter("heybox", doctor_out={"platform": "heybox", "ok": False})
        adapters = {"bilibili": ok, "heybox": bad}
        with mock.patch.object(cli, "list_adapters", return_value=["bilibili", "heybox"]), \
             mock.patch.object(cli, "get_adapter", side_effect=lambda p: adapters[p]):
            rc, out, _ = self._run(["doctor"])
        self.assertEqual(rc, 3)
        payload = json.loads(out)
        self.assertFalse(payload["ok"])
        self.assertEqual([p["platform"] for p in payload["platforms"]],
                         ["bilibili", "heybox"])
        with mock.patch.object(cli, "list_adapters", return_value=["bilibili"]), \
             mock.patch.object(cli, "get_adapter", return_value=ok):
            rc, out, _ = self._run(["doctor"])
        self.assertEqual(rc, 0)
        self.assertTrue(json.loads(out)["ok"])

    def test_platform_error_kind(self):
        fake = _FakeAdapter("heybox", call_error=HeyBoxError("风控", kind="risk"))
        with mock.patch.object(cli, "get_adapter", return_value=fake):
            rc, out, err = self._run(["heybox", "feed"])
        self.assertEqual(rc, 2)
        self.assertEqual(out, "")
        self.assertIn("[risk]", err)

    def test_unknown_capability_and_platform_without_subcommand(self):
        rc, _, err = self._run(["heybox", "no_such_cap"])
        self.assertEqual(rc, 2)
        self.assertIn("未知子命令", err)
        rc, _, err = self._run(["heybox"])
        self.assertEqual(rc, 2)
        self.assertIn("缺少子命令", err)

    def test_login_unsupported_platform(self):
        rc, _, err = self._run(["heybox", "login"])
        self.assertEqual(rc, 2)
        self.assertIn("不支持登录", err)

    def test_help(self):
        rc, out, _ = self._run(["--help"])
        self.assertEqual(rc, 0)
        self.assertIn("heybox", out)
        self.assertIn("platforms", out)

    def test_missing_required_positional_exits_2(self):
        rc, _, err = self._run(["heybox", "game"])
        self.assertEqual(rc, 2)
        self.assertIn("usage", err)

    def test_broken_pipe_exits_cleanly(self):
        class _BrokenPipe(io.StringIO):
            def write(self, s):
                raise BrokenPipeError("broken pipe")

        with redirect_stdout(_BrokenPipe()):
            rc = cli.main(["platforms"])
        self.assertEqual(rc, 0)


if __name__ == "__main__":
    unittest.main()
