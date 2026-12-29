# -*- coding: utf-8 -*-
"""B站 MCP 工具契约：统一 MCP server 下的 bilibili_* 工具 + 旧模块兼容入口（全离线）。"""
from __future__ import annotations

import json
import unittest
from unittest import mock

from adapters import mcp
from adapters.bilibili import mcp as bili_mcp
from adapters.bilibili.capabilities import CAPABILITIES


class BilibiliMcpToolsTest(unittest.TestCase):
    def test_bilibili_module_is_compat_shim(self):
        self.assertIs(bili_mcp.handle_message, mcp.handle_message)
        self.assertIs(bili_mcp.main, mcp.main)
        self.assertEqual(bili_mcp.SERVER_VERSION, mcp.SERVER_VERSION)
        self.assertEqual(bili_mcp.SERVER_VERSION, "0.2.0")

    def test_bilibili_tools_mirror_capabilities(self):
        tools = {t["name"]: t for t in mcp.tool_list()}
        bili_tools = {n: t for n, t in tools.items() if n.startswith("bilibili_")}
        self.assertEqual(set(bili_tools), {f"bilibili_{n}" for n in CAPABILITIES})
        self.assertEqual(len(bili_tools), 29)
        for name, cap in CAPABILITIES.items():
            tool = bili_tools[f"bilibili_{name}"]
            self.assertEqual(tool["description"], f"[bilibili] {cap.summary}")
            self.assertTrue(tool["annotations"]["readOnlyHint"])
            self.assertEqual(set(tool["inputSchema"]["properties"]),
                             {p.name for p in cap.params})
            self.assertEqual(set(tool["inputSchema"].get("required", [])),
                             {p.name for p in cap.params if p.required})

    def test_bilibili_search_schema(self):
        tools = {t["name"]: t for t in mcp.tool_list()}
        search = tools["bilibili_search"]["inputSchema"]
        self.assertEqual(search["properties"]["keyword"]["type"], "string")
        self.assertEqual(search["properties"]["page"]["type"], "integer")
        self.assertIn("keyword", search["required"])
        self.assertNotIn("page", search["required"])

    def test_bilibili_tool_call_dispatch(self):
        fake = mock.Mock()
        fake.return_value.call.return_value = {"platform": "bilibili", "items": [1, 2]}
        msg = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
               "params": {"name": "bilibili_search", "arguments": {"keyword": "原神"}}}
        with mock.patch.object(mcp, "get_adapter", fake):
            resp = mcp.handle_message(msg)
        result = resp["result"]
        self.assertFalse(result["isError"])
        self.assertEqual(json.loads(result["content"][0]["text"]),
                         {"platform": "bilibili", "items": [1, 2]})
        fake.assert_called_once_with("bilibili")
        fake.return_value.call.assert_called_once_with("search", keyword="原神")

    def test_bilibili_tool_error_is_error(self):
        fake = mock.Mock()
        fake.return_value.call.side_effect = RuntimeError("boom")
        msg = {"jsonrpc": "2.0", "id": 1, "method": "tools/call",
               "params": {"name": "bilibili_search", "arguments": {}}}
        with mock.patch.object(mcp, "get_adapter", fake):
            resp = mcp.handle_message(msg)
        self.assertTrue(resp["result"]["isError"])
        self.assertIn("[error] boom", resp["result"]["content"][0]["text"])


if __name__ == "__main__":
    unittest.main()
