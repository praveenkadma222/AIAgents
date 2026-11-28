#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Entry point: MCP server (stdio) for the code review agent.

Usage:
    python run_mcp_server.py
    python run_mcp_server.py --root D:\\source\\MyApp     (pre-index)

This project wraps the sibling `ai_agent` project (../ai_agent) - no pip
install needed; the path is resolved automatically.

Claude Desktop / OpenCode / VS Code Copilot config:
    command: python
    args:    [D:\\AIprojects\\AIOpenCode\\mcp_server\\run_mcp_server.py]
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))

from code_review_mcp.server import main  # noqa: E402

if __name__ == "__main__":
    main()
