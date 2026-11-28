# -*- coding: utf-8 -*-
"""Report orchestration: everything both the CLI and the MCP server need."""
import os
import re
import time

from ..utils.text import rel
from .dep_tree import DepTree, format_dep_tree, tree_edges
from .logic import business_logic_report, extract_conditions_from_lines
from .diagrams import edges_to_dot, edges_to_plantuml, mermaid_sanitize


def agent_review(cb, target):
    """Full review data for one target: deps tree + business logic + mermaid."""
    snip, why = cb.lookup(target)
    if not snip:
        raise LookupError("could not resolve target '%s'. Try routes/files listing first." % target)
    tree = DepTree(cb).build(snip)
    tree_text = format_dep_tree(tree, snip.name + "  (" + snip.kind + ")")
    plain, mermaid = business_logic_report(cb, snip, tree)
    return {
        "name": snip.name, "kind": snip.kind, "path": rel(cb.root, snip.path),
        "via": why or "name", "tree": tree_text, "logic": plain,
        "mermaid": mermaid, "snippet": snip, "rows": tree,
    }


def agent_diagram(cb, target, fmt="dot"):
    """Dependency graph of a target as Graphviz DOT or PlantUML source."""
    edges = tree_edges(agent_review(cb, target)["rows"])
    if fmt in ("plantuml", "puml"):
        return edges_to_plantuml(edges)
    return edges_to_dot(edges)


def agent_report_markdown(cb, target):
    """Full Markdown report (deps tree, logic text, Mermaid, DOT, PlantUML)."""
    rv = agent_review(cb, target)
    md = [
        "# Code Review Report - %s" % rv["name"],
        "",
        "- **Target**: %s [%s]  (%s) - resolved via %s" % (rv["name"], rv["kind"], rv["path"], rv["via"]),
        "- **Generated**: %s by code_review_agent (.NET + Angular)" % time.strftime("%Y-%m-%d %H:%M:%S"),
        "",
        "## Dependency tree (text format)",
        "",
        "```text",
        rv["tree"],
        "```",
        "",
        "## Business logic conditions (plain text)",
        "",
        "```text",
        rv["logic"] or "(no conditions found)",
        "```",
        "",
        "## Business logic graph (Mermaid)",
        "",
        "```mermaid",
        rv["mermaid"] or "(no conditions found)",
        "```",
    ]
    try:
        md += ["", "## Dependency graph (Graphviz DOT)", "", "```dot",
               agent_diagram(cb, target, "dot"), "```"]
    except Exception:
        pass
    try:
        md += ["", "## Dependency diagram (PlantUML)", "", "```plantuml",
               agent_diagram(cb, target, "plantuml"), "```"]
    except Exception:
        pass
    return rv, "\n".join(md)


def agent_save_report(cb, target, out_dir):
    """Write the Markdown report to disk and return its path."""
    os.makedirs(out_dir, exist_ok=True)
    rv, md = agent_report_markdown(cb, target)
    fname = "%s_review_%s.md" % (re.sub(r"[^\w.-]", "_", rv["name"]),
                                 time.strftime("%Y%m%d_%H%M%S"))
    path = os.path.join(out_dir, fname)
    with open(path, "w", encoding="utf-8") as f:
        f.write(md)
    return path


# --------------------------------------------------------------------------
# Consolidated stack summaries: ONE file for backend, ONE for frontend
# --------------------------------------------------------------------------

def _summary_mermaid(name, conds):
    """Mermaid flowchart of one entity's conditions."""
    lines = ["flowchart TD", "    START([Start])"]
    prev = "START"
    last = None
    for i, (ln, kind, cond, _t, _e, _r) in enumerate(conds, 1):
        nid = "C%d" % i
        last = nid
        lines.append('    %s{"%s"}' % (nid, mermaid_sanitize("%s: %s" % (kind, cond))))
        lines.append("    %s -->|%s line %d| %s" % (prev, name[:24], ln, nid))
        prev = nid
    lines.append("    END([End])")
    if last:
        lines.append("    %s --> END" % last)
    return "\n".join(lines)


def _summary_scope_match(kind, scope):
    if scope == "backend":
        return kind.startswith("cs-")
    return kind.startswith("angular") or kind == "ts-file"


def agent_summary(cb, scope="both", out_dir=None):
    """One consolidated summary file per stack (backend_summary.md /
    frontend_summary.md). Every class/component gets a section with its
    business-logic conditions and (when present) a Mermaid flowchart.

    Returns the list of files written."""
    written = []
    for sc in ("backend", "frontend"):
        if scope not in ("both", sc):
            continue
        seen_paths = set()
        sections = []
        entity_count = 0
        cond_count = 0
        for s in cb.snippets:
            if not _summary_scope_match(s.kind, sc) or s.path in seen_paths:
                continue
            seen_paths.add(s.path)
            sources = [(s.lines, None)]
            if s.kind == "angular-component":
                tpl = cb.template_of(s)
                if tpl:
                    sources.append((tpl.splitlines(), "template"))
            conds = []
            for lines, _note in sources:
                conds.extend(extract_conditions_from_lines(lines))
            cond_count += len(conds)
            entity_count += 1
            sections.append("")
            sections.append("### %s  `%s`" % (s.name, rel(cb.root, s.path)))
            sections.append("")
            sections.append("*kind:* %s | *conditions:* %d" % (s.kind, len(conds)))
            if conds:
                sections.append("")
                sections.append("Conditions:")
                sections.append("")
                for ln, kind, cond, then_a, _e, _r in conds:
                    sections.append("- line %d **[%s]** %s" % (ln, kind, cond))
                    if then_a:
                        sections.append("  - then: %s" % then_a)
                sections.append("")
                sections.append("```mermaid")
                sections.append(_summary_mermaid(s.name, conds))
                sections.append("```")
        stack = ".NET (ASP.NET Core / C#)" if sc == "backend" else "Angular (TypeScript)"
        md = ["# %s Summary - %s" % (stack, os.path.basename(cb.root)),
              "",
              "- **Generated**: %s by code_review_agent" % time.strftime("%Y-%m-%d %H:%M:%S"),
              "- **Scope**: %s" % sc,
              "- **Entities**: %d | **Conditions**: %d" % (entity_count, cond_count),
              "",
              "## Contents",
              ""] + sections
        if cond_count == 0:
            md.append("")
            md.append("*No business-logic conditions found.*")
        out_dir = out_dir or os.getcwd()
        os.makedirs(out_dir, exist_ok=True)
        fname = "backend_summary.md" if sc == "backend" else "frontend_summary.md"
        path = os.path.join(out_dir, fname)
        with open(path, "w", encoding="utf-8") as f:
            f.write("\n".join(md))
        written.append(path)
    return written
