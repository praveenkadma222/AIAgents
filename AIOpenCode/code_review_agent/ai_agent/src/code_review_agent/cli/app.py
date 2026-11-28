# -*- coding: utf-8 -*-
"""Interactive CLI agent loop + argparse entry point."""
import argparse
import os
import sys

from ..core.codebase import Codebase, list_routes
from ..core.dep_tree import DepTree, format_dep_tree
from ..core.logic import business_logic_report
from ..core.report import agent_diagram, agent_save_report, agent_summary
from ..llm.reviewer import build_llm_payload, llm_review
from ..utils.text import die, rel
from ..config import load_config, PROJECT_ROOT

HELP = """
COMMANDS
  root <path>        set / switch the codebase root directory
  routes             list discovered Angular + Web API routes
  review <name>      deps tree + business logic text + Mermaid graph (+ LLM)
  deps <name>        dependency tree (text format) for a component/route
  logic <name>       business-logic conditions (plain text + Mermaid graph)
  graph <name>       only the Mermaid graph of business logic
  dot <name>         dependency graph as Graphviz DOT
  puml <name>        dependency graph as PlantUML
  summary [scope]    ONE summary file per stack: backend_summary.md +
                     frontend_summary.md (scope: backend|frontend|both, default both)
  report <name>      per-component Markdown report
                     (both are saved under <ai_agent>/outputs/reports by default,
                      never inside the codebase being reviewed)
  llm <name>         only the LLM-written review
  files              list indexed files
  help               this help
  exit / quit        leave

<name> can be:  CustomerComponent | customer.component | CustomerService |
                IOrderRepository | /customers | api/orders | OrderController
"""

BANNER = r"""
=====================================================================
   CODE REVIEW AGENT  -  .NET (ASP.NET Core) + Angular
   deps in text format | business logic in graph + plain text
=====================================================================
"""


class Agent:
    def __init__(self, root=None, use_llm=True, cfg=None):
        self.use_llm = use_llm
        self.cfg = cfg or load_config()
        self.out_dir = None
        self.cb = None
        if root:
            self.set_root(root)

    def set_root(self, root):
        root = os.path.abspath(root)
        print("Indexing codebase:", root)
        self.cb = Codebase(root)
        print("  files indexed : %d" % len(self.cb.snippets))
        print("  angular       : %s" % ("yes" if self.cb.has_angular else "no"))
        print("  dotnet        : %s" % ("yes" if self.cb.has_dotnet else "no"))
        print("  angular routes: %d | api routes: %d" %
              (len(self.cb.angular_routes), len(self.cb.api_routes)))

    # ---- resolve helper -------------------------------------------------

    def resolve(self, name):
        if not self.cb:
            print("Set a codebase first:  root C:\\path\\to\\repo")
            return None
        snip, why = self.cb.lookup(name)
        if not snip:
            print("Could not resolve '%s'. Try 'routes' or 'files' to see names." % name)
            return None
        print("\n>> Target: %s [%s]  (%s)   via %s" %
              (snip.name, snip.kind, rel(self.cb.root, snip.path), why))
        return snip

    def walk(self, snip):
        max_depth = self.cfg.get("defaults", {}).get("max_depth", 12)
        tree = DepTree(self.cb, max_depth=max_depth).build(snip)
        return format_dep_tree(tree, snip.name + "  (" + snip.kind + ")"), tree

    # ---- commands ---------------------------------------------------------

    def cmd_deps(self, name):
        snip = self.resolve(name)
        if not snip:
            return
        tree_text, _ = self.walk(snip)
        print()
        print(tree_text)

    def cmd_logic(self, name, graph_only=False):
        snip = self.resolve(name)
        if not snip:
            return
        _, rows = self.walk(snip)
        plain, mermaid = business_logic_report(self.cb, snip, rows)
        if graph_only:
            print()
            print("```mermaid")
            print(mermaid if mermaid else "(no conditions found)")
            print("```")
            return
        print()
        print(plain)
        print()
        print("BUSINESS LOGIC GRAPH (Mermaid format)")
        print("=" * 60)
        print("```mermaid")
        print(mermaid if mermaid else "(no conditions found)")
        print("```")

    def cmd_diagram(self, name, fmt):
        if not self.cb:
            print("Set a codebase first:  root C:\\path\\to\\repo")
            return
        try:
            print()
            print(agent_diagram(self.cb, name, fmt))
        except LookupError as e:
            print(e)

    def _reports_dir(self):
        """Default reports location: <ai_agent project>/outputs/reports (absolute),
        so nothing is ever written inside the codebase being reviewed."""
        if self.out_dir:
            return self.out_dir
        reports_dir = self.cfg.get("defaults", {}).get("reports_dir", "outputs/reports")
        if os.path.isabs(reports_dir):
            return reports_dir
        return os.path.join(PROJECT_ROOT, reports_dir)

    def cmd_report(self, name):
        if not self.cb:
            print("Set a codebase first:  root C:\\path\\to\\repo")
            return
        try:
            path = agent_save_report(self.cb, name, self._reports_dir())
            print("Report saved: %s" % path)
        except LookupError as e:
            print(e)

    def cmd_summary(self, scope="both"):
        if not self.cb:
            print("Set a codebase first:  root C:\\path\\to\\repo")
            return
        if scope not in ("both", "backend", "frontend"):
            print("scope must be: backend | frontend | both")
            return
        for path in agent_summary(self.cb, scope, self._reports_dir()):
            print("Summary saved: %s" % path)

    def cmd_llm(self, name):
        snip = self.resolve(name)
        if not snip:
            return
        _, rows = self.walk(snip)
        payload = build_llm_payload(self.cb, snip, rows)
        if not self.use_llm:
            print("LLM disabled (--no-llm). Payload would be %d chars." % len(payload))
            return
        if not os.environ.get("OPENAI_API_KEY"):
            print("OPENAI_API_KEY not set - skipping LLM review.")
            print("(Set OPENAI_API_KEY / OPENAI_BASE_URL / OPENAI_MODEL, then retry.)")
            return
        print("\nCalling LLM for review of %s and its dependencies ..." % snip.name)
        out = llm_review(payload, self.cfg.get("llm"))
        print()
        print("AI CODE REVIEW (LLM)")
        print("=" * 60)
        print(out)

    def cmd_review(self, name):
        snip = self.resolve(name)
        if not snip:
            return
        tree_text, rows = self.walk(snip)
        plain, mermaid = business_logic_report(self.cb, snip, rows)

        print()
        print(tree_text)
        print()
        print(plain)
        print()
        print("BUSINESS LOGIC GRAPH (Mermaid format)")
        print("=" * 60)
        print("```mermaid")
        print(mermaid if mermaid else "(no conditions found)")
        print("```")

        if self.use_llm and os.environ.get("OPENAI_API_KEY"):
            payload = build_llm_payload(self.cb, snip, rows)
            print("\nCalling LLM for review ...")
            out = llm_review(payload, self.cfg.get("llm"))
            print()
            print("AI CODE REVIEW (LLM)")
            print("=" * 60)
            print(out)

    def cmd_files(self):
        if not self.cb:
            print("Set a codebase first:  root C:\\path\\to\\repo")
            return
        for s in sorted(self.cb.snippets, key=lambda x: rel(self.cb.root, x.path).lower()):
            print("  %-58s %s" % (rel(self.cb.root, s.path), s.kind))

    # ---- loop ---------------------------------------------------------------

    def loop(self):
        print(BANNER)
        if not self.cb:
            print("Set your codebase root first, e.g.:")
            print("  root C:\\source\\MyApp")
            print("  root C:\\source\\MyApp\\ClientApp   (Angular subfolder)")
            print()
        print(HELP)
        while True:
            try:
                raw = input("\nagent> ").strip()
            except (EOFError, KeyboardInterrupt):
                print()
                return
            if not raw:
                continue
            parts = raw.split(None, 1)
            cmd = parts[0].lower()
            arg = parts[1].strip() if len(parts) > 1 else ""
            try:
                if cmd in ("exit", "quit", "q"):
                    return
                elif cmd == "help":
                    print(HELP)
                elif cmd == "root" and arg:
                    self.set_root(arg)
                elif cmd == "routes":
                    print()
                    print(list_routes(self.cb) if self.cb else "Set a codebase first.")
                elif cmd == "files":
                    self.cmd_files()
                elif cmd in ("deps", "d") and arg:
                    self.cmd_deps(arg)
                elif cmd in ("logic", "l") and arg:
                    self.cmd_logic(arg)
                elif cmd in ("graph", "g") and arg:
                    self.cmd_logic(arg, graph_only=True)
                elif cmd in ("review", "r") and arg:
                    self.cmd_review(arg)
                elif cmd in ("dot",) and arg:
                    self.cmd_diagram(arg, "dot")
                elif cmd in ("puml", "plantuml") and arg:
                    self.cmd_diagram(arg, "plantuml")
                elif cmd in ("report", "save") and arg:
                    self.cmd_report(arg)
                elif cmd in ("summary", "summarize"):
                    self.cmd_summary(arg or "both")
                elif cmd in ("llm", "ai") and arg:
                    self.cmd_llm(arg)
                else:
                    print("Unknown command. Type 'help'.")
            except Exception as e:  # keep the loop alive
                print("command failed: %s" % e)


def main():
    ap = argparse.ArgumentParser(description="Code review agent for .NET + Angular")
    ap.add_argument("--root", help="repository root to index")
    ap.add_argument("--query", help="run a single review query and exit")
    ap.add_argument("--out", help="directory to save Markdown reports into "
                                  "(with --query, or 'report' command in interactive mode)")
    ap.add_argument("--no-llm", action="store_true", help="disable LLM calls")
    args = ap.parse_args()

    if sys.stdout and hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    agent = Agent(use_llm=not args.no_llm)
    if args.out:
        agent.out_dir = args.out
    if args.root:
        agent.set_root(args.root)
    if args.query:
        if not agent.cb:
            die("--query requires --root")
        agent.cmd_review(args.query)
        if args.out:
            try:
                path = agent_save_report(agent.cb, args.query, args.out)
                print("\nReport saved: %s" % path)
            except LookupError as e:
                die(str(e))
        return
    agent.loop()
