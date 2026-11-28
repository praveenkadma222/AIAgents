# MCP Server - Code Review Agent (.NET + Angular)

Standalone **Model Context Protocol (MCP) server** that wraps the sibling
`ai_agent` project and exposes its engine as tools for MCP clients:
Claude Desktop, OpenCode, VS Code Copilot Chat (Agent mode), Cursor, etc.

Pure Python 3.8+ stdlib — no pip packages required. The sibling
`../ai_agent/src` path is resolved automatically at startup.

## Structure

```text
mcp_server/
├── run_mcp_server.py              # entry point (python run_mcp_server.py)
├── src/code_review_mcp/server.py  # JSON-RPC stdio loop + tool dispatch
├── integrations/vscode-mcp.json   # ready-made VS Code / Copilot Chat config
├── tests/test_mcp.py              # protocol + tool tests
└── README.md
```

## Tools

| Tool | Purpose |
|---|---|
| `index_codebase` | Index a repo (`{ "root": "D:\\source\\MyApp" }`) — call first |
| `list_routes` | Every discovered Angular + Web API route |
| `review_code` | Full review: deps tree + business logic text + Mermaid |
| `dependency_tree` | Dependency tree only |
| `business_logic` | Conditions as `text` / `mermaid` / `both` |
| `export_diagram` | Dependency graph as `dot` / `plantuml` |
| `save_report` | Per-component Markdown report |
| `save_summary` | **ONE** `backend_summary.md` + `frontend_summary.md` with condition graphs |
| `llm_review` | LLM review (needs `OPENAI_API_KEY`) |

Reports/summaries are written to `../ai_agent/outputs/reports` by default
(overridable per call with `out_dir`) — **never inside the codebase being
reviewed**.

## Run

```text
python run_mcp_server.py                          # index via tools
python run_mcp_server.py --root D:\source\MyApp   # pre-index at startup
```

## Client wiring

**Claude Desktop** — `%APPDATA%\Claude\claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "code-review-agent": {
      "command": "python",
      "args": ["D:\\AIprojects\\AIOpenCode\\mcp_server\\run_mcp_server.py"]
    }
  }
}
```

**OpenCode** — `opencode.json`:

```json
{
  "mcp": {
    "code-review-agent": {
      "type": "local",
      "command": ["python", "D:\\AIprojects\\AIOpenCode\\mcp_server\\run_mcp_server.py"]
    }
  }
}
```

**VS Code / GitHub Copilot Chat (Agent mode)** — copy
`integrations/vscode-mcp.json` into any project as `.vscode/mcp.json`, then in
Copilot Chat switch to Agent mode and ask e.g. *"review the /orders route"*.
Type `#` in the chat box to pin a specific tool (`#review_code`, ...).

LLM env vars (`OPENAI_API_KEY`, `OPENAI_BASE_URL`, `OPENAI_MODEL`) can be set
in the client's `env` block or the OS environment.

## Tests

```text
python -m unittest discover -s tests
```
