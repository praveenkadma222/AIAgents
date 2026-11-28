# -*- coding: utf-8 -*-
"""MCP Server for the Code Review Agent (.NET + Angular) - standalone project.

Exposes the ai_agent engine (../ai_agent) as Model Context Protocol tools over
stdio (JSON-RPC 2.0, newline-delimited). Pure stdlib - no pip packages.
"""
import argparse
import json
import os
import sys

# Bootstrap: make the sibling ai_agent project importable regardless of cwd.
_THIS = os.path.dirname(os.path.abspath(__file__))            # src/code_review_mcp
_PROJECT = os.path.dirname(os.path.dirname(_THIS))            # mcp_server project root
_SIBLING_SRC = os.path.normpath(os.path.join(_PROJECT, "..", "ai_agent", "src"))
for _p in (os.path.join(_PROJECT, "src"), _SIBLING_SRC):
    if os.path.isdir(_p) and _p not in sys.path:
        sys.path.insert(0, _p)

from code_review_agent.core.codebase import Codebase, list_routes           # noqa: E402
from code_review_agent.core.report import agent_review, agent_diagram,      \
    agent_save_report, agent_summary                                        # noqa: E402
from code_review_agent.llm.reviewer import agent_llm                        # noqa: E402
from code_review_agent.config import load_config, PROJECT_ROOT              # noqa: E402

SERVER_INFO = {"name": "code-review-agent-mcp", "version": "1.2.0"}
DEFAULT_PROTOCOL = "2024-11-05"
SUPPORTED_PROTOCOLS = ("2024-11-05", "2025-03-26", "2025-06-18")

_cb = None      # cached Codebase
_cfg = None


# --------------------------------------------------------------------------
# Tool definitions
# --------------------------------------------------------------------------

def _schema(props, required=None):
    return {"type": "object", "properties": props, "required": required or []}


TOOL_DEFS = [
    {
        "name": "index_codebase",
        "description": "Index a .NET / Angular repository for code review. Call this "
                       "before any other tool. Auto-detects Angular, ASP.NET or mixed.",
        "inputSchema": _schema({
            "root": {"type": "string", "description": "Absolute path to the repository root"}
        }, ["root"]),
    },
    {
        "name": "list_routes",
        "description": "List every discovered Angular route (incl. lazy loadChildren) "
                       "and ASP.NET Web API route.",
        "inputSchema": _schema({}),
    },
    {
        "name": "review_code",
        "description": "Full review for a component/service/controller/route: entire "
                       "dependency tree (text), business-logic conditions (plain text with "
                       "file:line) and the same conditions as a Mermaid flowchart.",
        "inputSchema": _schema({
            "target": {"type": "string", "description": "Component/class name, file base name, "
                                                        "Angular route (/orders) or API route (api/orders)"}
        }, ["target"]),
    },
    {
        "name": "dependency_tree",
        "description": "Recursively trace all dependencies of a component/service/controller "
                       "and return them as an indented text tree with file paths.",
        "inputSchema": _schema({"target": {"type": "string"}}, ["target"]),
    },
    {
        "name": "business_logic",
        "description": "Extract every business-logic condition (if/else, switch, ternary, "
                       "guards, LINQ Where/Any, JS filter, *ngIf...) as plain text with "
                       "line numbers, as a Mermaid flowchart, or both.",
        "inputSchema": _schema({
            "target": {"type": "string"},
            "format": {"type": "string", "enum": ["text", "mermaid", "both"],
                       "description": "output format (default both)"}
        }, ["target"]),
    },
    {
        "name": "export_diagram",
        "description": "Export the dependency graph of a component as Graphviz DOT or "
                       "PlantUML source.",
        "inputSchema": _schema({
            "target": {"type": "string"},
            "format": {"type": "string", "enum": ["dot", "plantuml"], "description": "default dot"}
        }, ["target"]),
    },
    {
        "name": "save_report",
        "description": "Save a full Markdown review report for ONE component/route "
                       "(deps tree, business logic text, Mermaid, DOT, PlantUML) and return "
                       "its path. Reports are written to the agent project's outputs folder "
                       "by default - never inside the codebase being reviewed.",
        "inputSchema": _schema({
            "target": {"type": "string"},
            "out_dir": {"type": "string", "description": "optional absolute output directory"}
        }, ["target"]),
    },
    {
        "name": "save_summary",
        "description": "Generate the consolidated stack summaries: ONE backend_summary.md "
                       "and/or ONE frontend_summary.md covering every indexed class/component, "
                       "each with its business-logic conditions and Mermaid condition graphs. "
                       "Returns the file paths.",
        "inputSchema": _schema({
            "scope": {"type": "string", "enum": ["backend", "frontend", "both"],
                      "description": "default both"},
            "out_dir": {"type": "string", "description": "optional absolute output directory"}
        }),
    },
    {
        "name": "llm_review",
        "description": "Send the target plus its dependencies to an LLM (OpenAI-compatible; "
                       "needs OPENAI_API_KEY, optional OPENAI_BASE_URL/OPENAI_MODEL) and return "
                       "a written review with severity-tagged findings.",
        "inputSchema": _schema({"target": {"type": "string"}}, ["target"]),
    },
]


# --------------------------------------------------------------------------
# Tool dispatch
# --------------------------------------------------------------------------

def _need_cb(root=None):
    global _cb
    if root:
        _cb = Codebase(root)
        return _cb
    if _cb is None:
        raise LookupError("No codebase indexed. Call the index_codebase tool first "
                          "with { root: <repository path> }.")
    return _cb


def _report_block(rv):
    return "%s\n\n%s\n\n%s" % (rv["tree"], rv["logic"], rv["mermaid"] or "(no conditions)")


def _default_out_dir():
    reports_dir = _cfg.get("defaults", {}).get("reports_dir", "outputs/reports")
    if os.path.isabs(reports_dir):
        return reports_dir
    return os.path.join(PROJECT_ROOT, reports_dir)


def dispatch_tool(name, args):
    """Run one tool. Raises LookupError for unresolvable targets."""
    global _cfg
    _cfg = _cfg or load_config()

    if name == "index_codebase":
        root = args.get("root")
        if not root:
            raise LookupError("'root' is required")
        cb = _need_cb(root)
        return ("Indexed: %d files | angular: %s | dotnet: %s | "
                "angular routes: %d | api routes: %d\nroot: %s" % (
                    len(cb.snippets), "yes" if cb.has_angular else "no",
                    "yes" if cb.has_dotnet else "no",
                    len(cb.angular_routes), len(cb.api_routes), cb.root))

    if name == "list_routes":
        return list_routes(_need_cb())

    if name == "review_code":
        cb = _need_cb()
        rv = agent_review(cb, args.get("target", ""))
        return ("Target: %s [%s] (%s) via %s\n\n%s" %
                (rv["name"], rv["kind"], rv["path"], rv["via"], _report_block(rv)))

    if name == "dependency_tree":
        cb = _need_cb()
        rv = agent_review(cb, args.get("target", ""))
        return rv["tree"]

    if name == "business_logic":
        cb = _need_cb()
        rv = agent_review(cb, args.get("target", ""))
        fmt = (args.get("format") or "both").lower()
        if fmt == "text":
            return rv["logic"]
        if fmt == "mermaid":
            return "```mermaid\n%s\n```" % (rv["mermaid"] or "(no conditions)")
        return rv["logic"] + "\n\n```mermaid\n" + (rv["mermaid"] or "(no conditions)") + "\n```"

    if name == "export_diagram":
        cb = _need_cb()
        fmt = (args.get("format") or "dot").lower()
        return agent_diagram(cb, args.get("target", ""), fmt)

    if name == "save_report":
        cb = _need_cb()
        out_dir = args.get("out_dir") or _default_out_dir()
        path = agent_save_report(cb, args.get("target", ""), out_dir)
        return "Report saved: %s" % path

    if name == "save_summary":
        cb = _need_cb()
        scope = (args.get("scope") or "both").lower()
        if scope not in ("both", "backend", "frontend"):
            raise LookupError("scope must be backend | frontend | both")
        out_dir = args.get("out_dir") or _default_out_dir()
        paths = agent_summary(cb, scope, out_dir)
        return "Summary saved:\n" + "\n".join(paths)

    if name == "llm_review":
        cb = _need_cb()
        if not os.environ.get("OPENAI_API_KEY"):
            return ("OPENAI_API_KEY is not set, so no LLM review was performed. "
                    "Set OPENAI_API_KEY / OPENAI_BASE_URL / OPENAI_MODEL in the MCP server "
                    "environment and retry.")
        return agent_llm(cb, args.get("target", ""), _cfg.get("llm"))

    raise LookupError("unknown tool: %s" % name)


def handle_tools_call(params):
    try:
        text = dispatch_tool(params.get("name", ""), params.get("arguments") or {})
        return {"content": [{"type": "text", "text": text}], "isError": False}
    except LookupError as e:
        return {"content": [{"type": "text", "text": str(e)}], "isError": True}
    except Exception as e:  # noqa: BLE001 - never crash the server loop
        return {"content": [{"type": "text",
                             "text": "tool failed: %s: %s" % (type(e).__name__, e)}],
                "isError": True}


def handle_initialize(params):
    ver = params.get("protocolVersion") if isinstance(params, dict) else None
    return {
        "protocolVersion": ver if ver in SUPPORTED_PROTOCOLS else DEFAULT_PROTOCOL,
        "capabilities": {"tools": {"listChanged": False}},
        "serverInfo": SERVER_INFO,
    }


# --------------------------------------------------------------------------
# JSON-RPC stdio loop
# --------------------------------------------------------------------------

def send(msg):
    sys.stdout.write(json.dumps(msg, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def main():
    ap = argparse.ArgumentParser(description="MCP server for the code review agent")
    ap.add_argument("--root", help="pre-index this repository root at startup")
    args = ap.parse_args()

    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass

    if args.root:
        try:
            global _cb
            _cb = Codebase(args.root)
            sys.stderr.write("[code-review-agent] pre-indexed %s (%d files)\n"
                             % (args.root, len(_cb.snippets)))
        except Exception as e:  # noqa: BLE001
            sys.stderr.write("[code-review-agent] pre-index failed: %s\n" % e)

    for raw in sys.stdin:
        raw = raw.strip()
        if not raw:
            continue
        try:
            msg = json.loads(raw)
        except json.JSONDecodeError:
            continue
        method = msg.get("method")
        id_ = msg.get("id")
        if method == "initialize":
            send({"jsonrpc": "2.0", "id": id_,
                  "result": handle_initialize(msg.get("params") or {})})
        elif method == "tools/list":
            send({"jsonrpc": "2.0", "id": id_, "result": {"tools": TOOL_DEFS}})
        elif method == "tools/call":
            send({"jsonrpc": "2.0", "id": id_,
                  "result": handle_tools_call(msg.get("params") or {})})
        elif method == "ping":
            if id_ is not None:
                send({"jsonrpc": "2.0", "id": id_, "result": {}})
        elif method is None or id_ is None:
            # client response or notification (notifications/initialized etc.)
            continue
        else:
            send({"jsonrpc": "2.0", "id": id_,
                  "error": {"code": -32601, "message": "method not found: %s" % method}})
