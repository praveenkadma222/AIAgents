# -*- coding: utf-8 -*-
"""Tests for the standalone MCP server project."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))       # mcp_server/
AI_AGENT_SRC = os.path.normpath(os.path.join(ROOT, "..", "ai_agent", "src"))
for p in (os.path.join(ROOT, "src"), AI_AGENT_SRC):
    if p not in sys.path:
        sys.path.insert(0, p)

from code_review_mcp.server import dispatch_tool, handle_tools_call      # noqa: E402

SAMPLE = os.path.normpath(os.path.join(ROOT, "..", "ai_agent", "samples", "sample_app"))


class TestMcpTools(unittest.TestCase):
    def test_full_flow(self):
        stats = dispatch_tool("index_codebase", {"root": SAMPLE})
        self.assertIn("Indexed:", stats)
        routes = dispatch_tool("list_routes", {})
        self.assertIn("/orders", routes)
        tree = dispatch_tool("dependency_tree", {"target": "/admin"})
        self.assertIn("AdminComponent", tree)
        logic = dispatch_tool("business_logic",
                              {"target": "OrderListComponent", "format": "mermaid"})
        self.assertIn("flowchart TD", logic)
        dot = dispatch_tool("export_diagram", {"target": "OrdersController", "format": "dot"})
        self.assertIn("digraph dependencies", dot)

    def test_save_summary(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            out = dispatch_tool("save_summary", {"scope": "both", "out_dir": tmp})
            self.assertIn("backend_summary.md", out)
            self.assertIn("frontend_summary.md", out)

    def test_error_wrapped(self):
        dispatch_tool("index_codebase", {"root": SAMPLE})  # ensure indexed
        result = handle_tools_call(
            {"name": "review_code", "arguments": {"target": "does-not-exist"}})
        self.assertTrue(result.get("isError"))
        self.assertIn("could not resolve", result["content"][0]["text"])

    def test_unknown_tool(self):
        result = handle_tools_call({"name": "nope", "arguments": {}})
        self.assertTrue(result.get("isError"))


if __name__ == "__main__":
    unittest.main()
