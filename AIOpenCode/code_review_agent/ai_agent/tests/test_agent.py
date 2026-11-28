# -*- coding: utf-8 -*-
"""Unit tests for the code review agent (runnable with `python -m unittest` or pytest)."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

from code_review_agent.core.codebase import Codebase, list_routes          # noqa: E402
from code_review_agent.core.report import agent_review, agent_diagram,     \
    agent_report_markdown, agent_summary                                   # noqa: E402
from code_review_agent.core.diagrams import edges_to_plantuml              # noqa: E402
from code_review_agent.core.dep_tree import tree_edges                     # noqa: E402

SAMPLE = os.path.join(ROOT, "samples", "sample_app")


class TestCodebase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cb = Codebase(SAMPLE)

    def test_indexes_both_stacks(self):
        self.assertTrue(self.cb.has_angular)
        self.assertTrue(self.cb.has_dotnet)

    def test_lookup_component_by_name(self):
        snip, why = self.cb.lookup("OrderListComponent")
        self.assertEqual(snip.name, "OrderListComponent")

    def test_lookup_angular_route(self):
        snip, why = self.cb.lookup("/orders")
        self.assertEqual(snip.name, "OrderListComponent")
        self.assertTrue(why.startswith("route:"))

    def test_lookup_lazy_route(self):
        snip, why = self.cb.lookup("/admin")
        self.assertEqual(snip.name, "AdminModule")
        self.assertIn("lazy", why)

    def test_lookup_api_route(self):
        snip, why = self.cb.lookup("api/orders")
        self.assertEqual(snip.name, "OrdersController")

    def test_routes_listing(self):
        out = list_routes(self.cb)
        self.assertIn("/orders", out)
        self.assertIn("GET", out)


class TestReview(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cb = Codebase(SAMPLE)

    def test_angular_dep_tree(self):
        rv = agent_review(self.cb, "OrderListComponent")
        self.assertIn("OrderService", rv["tree"])
        self.assertIn("DiscountPipe", rv["tree"])

    def test_lazy_module_tree(self):
        rv = agent_review(self.cb, "/admin")
        self.assertIn("AdminComponent", rv["tree"])

    def test_dotnet_dep_tree(self):
        rv = agent_review(self.cb, "OrdersController")
        self.assertIn("OrderService", rv["tree"])
        self.assertIn("AppDbContext", rv["tree"])

    def test_business_logic_text_and_mermaid(self):
        rv = agent_review(self.cb, "OrderListComponent")
        self.assertIn("PENDING", rv["logic"])
        self.assertIn("line 28", rv["logic"])
        self.assertTrue(rv["mermaid"].startswith("flowchart TD"))
        self.assertIn("START", rv["mermaid"])

    def test_dot_export(self):
        dot = agent_diagram(self.cb, "OrderListComponent", "dot")
        self.assertTrue(dot.startswith("digraph dependencies {"))
        self.assertIn("order.service.ts", dot)

    def test_plantuml_export(self):
        puml = agent_diagram(self.cb, "OrderListComponent", "plantuml")
        self.assertTrue(puml.startswith("@startuml"))
        self.assertTrue(puml.endswith("@enduml"))

    def test_markdown_report_structure(self):
        rv, md = agent_report_markdown(self.cb, "OrderListComponent")
        for header in ("## Dependency tree", "## Business logic conditions",
                       "## Business logic graph (Mermaid)", "## Dependency graph (Graphviz DOT)",
                       "## Dependency diagram (PlantUML)"):
            self.assertIn(header, md)


class TestEdges(unittest.TestCase):
    def test_tree_edges_parenting(self):
        rows = [("root [x]", "a.ts", 0), ("injects -> b [y]", "b.ts", 1),
                ("uses -> c [z]", "c.ts", 1), ("deep -> d [w]", "d.ts", 2)]
        edges = tree_edges(rows)
        self.assertEqual(edges[0], ("a.ts", "b.ts", "injects"))
        self.assertEqual(edges[2], ("c.ts", "d.ts", "deep"))
        self.assertTrue(edges_to_plantuml(edges).startswith("@startuml"))


class TestSummary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cb = Codebase(SAMPLE)

    def test_summary_writes_both_files(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            paths = agent_summary(self.cb, "both", tmp)
            self.assertEqual(len(paths), 2)
            names = {os.path.basename(p) for p in paths}
            self.assertEqual(names, {"backend_summary.md", "frontend_summary.md"})
            backend = open([p for p in paths if "backend" in p][0], encoding="utf-8").read()
            self.assertIn("OrdersController", backend)
            self.assertIn("flowchart TD", backend)
            frontend = open([p for p in paths if "frontend" in p][0], encoding="utf-8").read()
            self.assertIn("OrderListComponent", frontend)
            self.assertIn("DiscountPipe", frontend)

    def test_summary_single_scope(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            paths = agent_summary(self.cb, "frontend", tmp)
            self.assertEqual(len(paths), 1)
            self.assertIn("frontend_summary.md", paths[0])


if __name__ == "__main__":
    unittest.main()
