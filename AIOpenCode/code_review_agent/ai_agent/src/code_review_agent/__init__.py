"""Code Review AI Agent (.NET + Angular).

A static-analysis + LLM agent that, given a component/service/controller name
or a route, traces the entire dependency tree (text), extracts business-logic
conditions (plain text + Mermaid graph), exports dependency diagrams
(Graphviz/PlantUML), saves Markdown reports, and reviews code via any
OpenAI-compatible LLM. Ships with a CLI and an MCP server.
"""

__version__ = "1.1.0"

from .core.codebase import Codebase, Snippet, list_routes
from .core.dep_tree import DepTree, format_dep_tree, tree_edges
from .core.logic import business_logic_report, extract_conditions
from .core.diagrams import edges_to_dot, edges_to_plantuml
from .core.report import (
    agent_review,
    agent_diagram,
    agent_report_markdown,
    agent_save_report,
)
from .llm.reviewer import llm_review, build_llm_payload, agent_llm

__all__ = [
    "Codebase", "Snippet", "list_routes",
    "DepTree", "format_dep_tree", "tree_edges",
    "business_logic_report", "extract_conditions",
    "edges_to_dot", "edges_to_plantuml",
    "agent_review", "agent_diagram", "agent_report_markdown", "agent_save_report",
    "llm_review", "build_llm_payload", "agent_llm",
]
