# -*- coding: utf-8 -*-
"""MCP stdio server 测试：协议握手 / tools 映射 / 错误通道（全离线）。"""
from __future__ import annotations

import io
import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest import mock

from adapters.bilibili import mcp
from adapters.bilibili.capabilities import CAPABILITIES
from adapters.bilibili.client import BiliError


def _request(method, params=None, req_id=1):
    msg = {"jsonrpc": "2.0", "id": req_id, "method": method}
    if params is not None:
        msg["params"] = params
    return msg


class McpProtocolTest(unittest.TestCase):
    def test_initialize_reports_server_and_echoes_protocol(self):
        resp = mcp.handle_message(_request("initialize", {"protocolVersion": "2025-03-26"}))
        result = resp["result"]
        self.assertEqual(result["protocolVersion"], "2025-03-26")
        self.assertEqual(result["serverInfo"], {"name": "cn-reach", "version": "0.1.0"})
        self.assertIn("tools", result["capabilities"])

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

    def test_tools_list_mirrors_capability_registry(self):
        tools = mcp.handle_message(_request("tools/list"))["result"]["tools"]
        self.assertEqual({t["name"] for t in tools}, set(CAPABILITIES))
        self.assertEqual(len(tools), 29)
        for t in tools:
            cap = CAPABILITIES[t["name"]]
            self.assertEqual(t["description"], cap.summary)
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
        search = tools["search"]["inputSchema"]
        self.assertEqual(search["properties"]["keyword"]["type"], "string")
        self.assertEqual(search["properties"]["page"]["type"], "integer")
        self.assertIn("keyword", search["required"])
        self.assertNotIn("page", search["required"])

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


class McpToolsCallTest(unittest.TestCase):
    def _call(self, name="search", arguments=None):
        return mcp.handle_message(
            _request("tools/call", {"name": name, "arguments": arguments or {}}))

    def test_tools_call_success_returns_json_text(self):
        fake = mock.Mock()
        fake.return_value.call.return_value = {"platform": "bilibili", "items": [1, 2]}
        with mock.patch.object(mcp, "BilibiliAdapter", fake):
            resp = self._call("search", {"keyword": "原神"})
        result = resp["result"]
        self.assertFalse(result["isError"])
        self.assertEqual(json.loads(result["content"][0]["text"]),
                         {"platform": "bilibili", "items": [1, 2]})
        fake.return_value.call.assert_called_once_with("search", keyword="原神")

    def test_tools_call_unknown_tool_is_error(self):
        resp = self._call("not_a_tool")
        self.assertTrue(resp["result"]["isError"])
        self.assertIn("未知工具", resp["result"]["content"][0]["text"])

    def test_tools_call_bili_error_is_error(self):
        fake = mock.Mock()
        fake.return_value.call.side_effect = BiliError("风控", kind="risk")
        with mock.patch.object(mcp, "BilibiliAdapter", fake):
            resp = self._call("search", {"keyword": "x"})
        self.assertTrue(resp["result"]["isError"])
        self.assertIn("[risk] 风控", resp["result"]["content"][0]["text"])

    def test_tools_call_value_error_is_usage_error(self):
        fake = mock.Mock()
        fake.return_value.call.side_effect = ValueError("search: 缺少必填参数 keyword")
        with mock.patch.object(mcp, "BilibiliAdapter", fake):
            resp = self._call("search", {})
        self.assertTrue(resp["result"]["isError"])
        self.assertIn("[usage]", resp["result"]["content"][0]["text"])

    def test_non_dict_arguments_rejected(self):
        resp = mcp.handle_message(
            _request("tools/call", {"name": "search", "arguments": []}))
        self.assertTrue(resp["result"]["isError"])


if __name__ == "__main__":
    unittest.main()
