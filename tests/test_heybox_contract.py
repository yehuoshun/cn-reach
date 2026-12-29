# -*- coding: utf-8 -*-
"""小黑盒能力契约测试（横向通用断言，全离线）。"""
from __future__ import annotations

import inspect
import json
import unittest
from unittest import mock

from adapters import get_adapter
from adapters.heybox import client
from adapters.heybox.adapter import HeyBoxAdapter
from adapters.heybox.capabilities import CAPABILITIES, catalog
from adapters.heybox.capabilities.spec import Capability, param

NAME_RE = r"^[a-z][a-z0-9_]*$"


class RegistryContractTest(unittest.TestCase):
    def test_capabilities_well_formed(self):
        self.assertEqual(len(CAPABILITIES), 20)
        for name, cap in CAPABILITIES.items():
            with self.subTest(cap=name):
                self.assertIsInstance(cap, Capability)
                self.assertEqual(name, cap.name)
                self.assertRegex(cap.name, NAME_RE)
                self.assertTrue(str(cap.summary).strip())
                self.assertTrue(callable(cap.handler))
                self.assertFalse(cap.auth)
                self.assertFalse(cap.mutating)
                for prm in cap.params:
                    self.assertRegex(prm.name, NAME_RE)
                    self.assertIsInstance(prm.type, type)
                    if prm.required:
                        self.assertIsNone(prm.default)

    def test_every_handler_matches_signature(self):
        for name, cap in CAPABILITIES.items():
            with self.subTest(cap=name):
                sig = inspect.signature(cap.handler)
                params = list(sig.parameters.values())
                self.assertTrue(params, f"{name}: handler 至少收 adapter")
                var_kw = any(p.kind is p.VAR_KEYWORD for p in params)
                declared = {p.name for p in params
                            if p.kind in (p.POSITIONAL_OR_KEYWORD, p.KEYWORD_ONLY)}
                for prm in cap.params:
                    self.assertTrue(var_kw or prm.name in declared,
                                    f"{name}: 声明了参数 {prm.name} 但 handler 不接")


class CatalogContractTest(unittest.TestCase):
    BANNED = ("http://", "https://", "xiaoheihe", "/bbs/", "/game/", "/oa/",
              "/wiki/", "hkey", "nonce")

    def test_catalog_has_no_url_or_endpoint(self):
        blob = json.dumps(catalog(), ensure_ascii=False).lower()
        for bad in self.BANNED:
            with self.subTest(token=bad):
                self.assertNotIn(bad.lower(), blob)

    def test_catalog_shape(self):
        rows = catalog()
        self.assertIsInstance(rows, list)
        self.assertEqual({r["name"] for r in rows}, set(CAPABILITIES))
        for row in rows:
            with self.subTest(cap=row["name"]):
                self.assertEqual({"name", "summary", "auth", "params"} - set(row), set())
                self.assertIsInstance(row["auth"], bool)
                self.assertIsInstance(row["params"], list)
                for prm in row["params"]:
                    self.assertEqual({"name", "type", "required", "default"} - set(prm), set())


class BindContractTest(unittest.TestCase):
    def test_unknown_param_rejected(self):
        for cap in CAPABILITIES.values():
            with self.subTest(cap=cap.name), self.assertRaises(ValueError):
                cap.bind(__no_such_param__=1)

    def test_missing_required_rejected(self):
        cap = Capability(name="synthetic", summary="合成能力，仅用于契约测试",
                         handler=lambda ad, **kw: {},
                         params=(param("target", required=True),))
        with self.assertRaises(ValueError):
            cap.bind()
        self.assertEqual(cap.bind(target="x")["target"], "x")
        for real in CAPABILITIES.values():
            if any(p.required for p in real.params):
                with self.subTest(cap=real.name), self.assertRaises(ValueError):
                    real.bind()

    def test_defaults_applied(self):
        cap = Capability(name="synthetic2", summary="合成能力，仅用于契约测试",
                         handler=lambda ad, **kw: {},
                         params=(param("limit", int, default=20),))
        self.assertEqual(cap.bind(), {"limit": 20})
        self.assertEqual(cap.bind(limit=5), {"limit": 5})


class AdapterContractTest(unittest.TestCase):
    def test_registry_and_metadata(self):
        ad = get_adapter("heybox")
        self.assertIsInstance(ad, HeyBoxAdapter)
        self.assertEqual(ad.name, "heybox")
        self.assertTrue(ad.title)
        self.assertTrue(ad.backends)
        self.assertIn(ad.active_backend, ad.backends)

    def test_unknown_capability_raises_keyerror(self):
        with self.assertRaises(KeyError):
            HeyBoxAdapter().call("no_such_cap")

    def test_all_capabilities_smoke_with_empty_payload(self):
        ad = HeyBoxAdapter()
        for cap in CAPABILITIES.values():
            kwargs = {}
            for prm in cap.params:
                if prm.required:
                    kwargs[prm.name] = 1 if prm.type is int else "x"
            with self.subTest(cap=cap.name), \
                 mock.patch.object(client, "get_result", return_value={}):
                out = ad.call(cap.name, **kwargs)
            self.assertIsInstance(out, dict)
            self.assertEqual(out.get("platform"), "heybox")

    def test_doctor_ok_and_error(self):
        with mock.patch.object(client, "get_result", return_value={}):
            out = HeyBoxAdapter().doctor()
        self.assertTrue(out["ok"])
        self.assertTrue(out["anonymous"])
        with mock.patch.object(client, "get_result",
                               side_effect=client.HeyBoxError("风控", kind="risk")):
            out = HeyBoxAdapter().doctor()
        self.assertFalse(out["ok"])
        self.assertEqual(out["kind"], "risk")


if __name__ == "__main__":
    unittest.main()
