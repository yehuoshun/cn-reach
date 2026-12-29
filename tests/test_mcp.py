# -*- coding: utf-8 -*-
"""统一 MCP server 测试：协议握手 / 多平台工具映射 / 错误通道（全离线）。"""
from __future__ import annotations

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from adapters import mcp
from adapters.bilibili.capabilities import CAPABILITIES as BILI_CAPS
from adapters.bilibili.client import BiliError
from adapters.heybox.capabilities import CAPABILITIES as HEYBOX_CAPS
from adapters.heybox.client import HeyBoxError


def _request(method, params=None, req_id=1):
    msg = {"jsonrpc": "2.0", "id": req_id, "method": method}
    if params is not None:
        msg["params"] = params
    return msg


class UnifiedMcpProtocolTest(unittest.TestCase):
    def test_initialize_reports_server_and_echoes_protocol(self):
        resp = mcp.handle_message(_request("initialize", {"protocolVersion": "2025-03-26"}))
        result = resp["result"]
        self.assertEqual(result["protocolVersion"], "2025-03-26")
        self.assertEqual(result["serverInfo"], {"name": "cn-reach", "version": "0.2.0"})
        self.assertIn("tools", result["capabilities"])
        self.assertIn("bilibili", result["instructions"])
        self.assertIn("heybox", result["instructions"])

    def test_initialize_falls_back_to_default_protocol(self):
        resp = mcp.handle_message(_request("initialize", {}))
        self.assertEqual(resp["result"]["protocolVersion"], mcp.DEFAULT_PROTOCOL_VERSION)

    def test_ping(self):
        self.assertEqual(mcp.handle_message(_request("ping"))["result"], {})

    def test_notification_returns_none(self):
        self.assertIsNone(mcp.handle_message(
            {"jsonrpc": "2.0", "method": "notifications/initialized"}))

    def test_unknown_method_is_32601(self):
        resp = mcp.handle_message(_request("resources/list"))
        self.assertEqual(resp["error"]["code"], -32601)

    def test_tools_list_mirrors_all_capabilities_with_platform_prefix(self):
        tools = mcp.handle_message(_request("tools/list"))["result"]["tools"]
        expected = {f"bilibili_{n}": (BILI_CAPS[n], "bilibili") for n in BILI_CAPS}
        expected.update({f"heybox_{n}": (HEYBOX_CAPS[n], "heybox") for n in HEYBOX_CAPS})
        self.assertEqual({t["name"] for t in tools}, set(expected))
        self.assertEqual(len(tools), len(BILI_CAPS) + len(HEYBOX_CAPS))
        for t in tools:
            cap, platform = expected[t["name"]]
            self.assertEqual(t["description"], f"[{platform}] {cap.summary}")
            self.assertTrue(t["annotations"]["readOnlyHint"])
            schema = t["inputSchema"]
            self.assertEqual(schema["type"], "object")
            self.assertEqual(set(schema["properties"]), {p.name for p in cap.params})
            self.assertEqual(set(schema.get("required", [])),
                             {p.name for p in cap.params if p.required})
            for prop in schema["properties"].values():
                self.assertIn(prop["type"], ("string", "integer", "boolean", "number"))

    def test_input_schema_types_and_required(self):
        tools = {t["name"]: t for t in mcp.tool_list()}
        search = tools["heybox_search"]["inputSchema"]
        self.assertEqual(search["properties"]["keyword"]["type"], "string")
        self.assertEqual(search["properties"]["limit"]["type"], "integer")
        self.assertIn("keyword", search["required"])
        self.assertNotIn("limit", search["required"])
        bili_search = tools["bilibili_search"]["inputSchema"]
        self.assertIn("keyword", bili_search["required"])

    def test_serve_reads_json_lines_and_survives_bad_json(self):
        inp = io.StringIO(
            json.dumps(_request("initialize", {"protocolVersion": "2024-11-05"})) + "\n"
            + "not json\n"
            + json.dumps(_request("ping", req_id=2)) + "\n"
            + json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}) + "\n"
        )
        out = io.StringIO()
        self.assertEqual(mcp.serve(inp, out), 0)
        lines = [json.loads(x) for x in out.getvalue().splitlines()]
        self.assertEqual(len(lines), 3)
        self.assertIn("result", lines[0])
        self.assertEqual(lines[1]["error"]["code"], -32700)
        self.assertEqual(lines[2]["id"], 2)

    def test_main_help_and_unknown_arg(self):
        out = io.StringIO()
        with redirect_stdout(out):
            rc = mcp.main(["--help"])
        self.assertEqual(rc, 0)
        self.assertIn("MCP", out.getvalue())
        err = io.StringIO()
        with redirect_stderr(err):
            rc = mcp.main(["bogus"])
        self.assertEqual(rc, 2)


class UnifiedMcpToolsCallTest(unittest.TestCase):
    def _call(self, name, arguments=None):
        return mcp.handle_message(
            _request("tools/call", {"name": name, "arguments": arguments if arguments is not None else {}}))

    def test_heybox_tool_call_dispatches_to_platform_adapter(self):
        fake = mock.Mock()
        fake.return_value.call.return_value = {"platform": "heybox", "items": [1]}
        with mock.patch.object(mcp, "get_adapter", fake):
            resp = self._call("heybox_search", {"keyword": "黑神话"})
        result = resp["result"]
        self.assertFalse(result["isError"])
        self.assertEqual(json.loads(result["content"][0]["text"]),
                         {"platform": "heybox", "items": [1]})
        fake.assert_called_once_with("heybox")
        fake.return_value.call.assert_called_once_with("search", keyword="黑神话")

    def test_bilibili_tool_call_dispatches_to_platform_adapter(self):
        fake = mock.Mock()
        fake.return_value.call.return_value = {"platform": "bilibili", "items": []}
        with mock.patch.object(mcp, "get_adapter", fake):
            resp = self._call("bilibili_search", {"keyword": "原神"})
        self.assertFalse(resp["result"]["isError"])
        fake.assert_called_once_with("bilibili")
        fake.return_value.call.assert_called_once_with("search", keyword="原神")

    def test_unknown_tool_and_unprefixed_name_are_errors(self):
        for name in ("not_a_tool", "search", "heybox_", "nope_search"):
            with self.subTest(name=name):
                resp = self._call(name)
                self.assertTrue(resp["result"]["isError"])
                self.assertIn("未知工具", resp["result"]["content"][0]["text"])

    def test_errors_are_mapped_by_kind(self):
        cases = [
            (BiliError("风控", kind="risk"), "[risk] 风控"),
            (HeyBoxError("验证码", kind="risk"), "[risk] 验证码"),
            (ValueError("bad"), "[usage] bad"),
            (RuntimeError("boom"), "[error] boom"),
        ]
        for exc, expected in cases:
            with self.subTest(exc=type(exc).__name__):
                fake = mock.Mock()
                fake.return_value.call.side_effect = exc
                with mock.patch.object(mcp, "get_adapter", return_value=fake.return_value):
                    resp = self._call("heybox_feed")
                self.assertTrue(resp["result"]["isError"])
                self.assertIn(expected, resp["result"]["content"][0]["text"])

    def test_non_dict_arguments_rejected(self):
        resp = mcp.handle_message(
            _request("tools/call", {"name": "heybox_search", "arguments": []}))
        self.assertTrue(resp["result"]["isError"])


if __name__ == "__main__":
    unittest.main()
