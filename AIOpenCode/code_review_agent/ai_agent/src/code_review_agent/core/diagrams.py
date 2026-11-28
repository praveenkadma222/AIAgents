# -*- coding: utf-8 -*-
"""Diagram exporters: Mermaid, Graphviz DOT, PlantUML."""
import os
import re
from collections import OrderedDict

from ..utils.text import truncate


def mermaid_sanitize(s):
    """Make arbitrary condition text safe inside a quoted Mermaid node label."""
    s = str(s).replace('"', "'")
    s = s.replace(">", "&gt;").replace("<", "&lt;")
    s = re.sub(r"[\{\}]", "", s)
    s = re.sub(r"[#;]", " ", s)
    return truncate(s, 70)


def edges_to_dot(edges):
    """Dependency edges -> Graphviz DOT source."""
    nodes = OrderedDict()
    for p, c, _ in edges:
        nodes[p] = os.path.basename(p)
        nodes[c] = os.path.basename(c)
    out = ["digraph dependencies {", "    rankdir=LR;",
           '    node [shape=box, style="rounded,filled", fillcolor="#E8F0FE"];']
    for path_id, base in nodes.items():
        out.append('    "%s" [label="%s"];' % (path_id, base))
    for p, c, el in edges:
        edge = ' [label="%s"]' % el if el else ""
        out.append('    "%s" -> "%s"%s;' % (p, c, edge))
    out.append("}")
    return "\n".join(out)


def edges_to_plantuml(edges):
    """Dependency edges -> PlantUML diagram source."""
    out = ["@startuml", "left to right direction",
           "skinparam linetype ortho"]
    for p, c, el in edges:
        out.append('"%s" --> "%s"%s' % (os.path.basename(p), os.path.basename(c),
                                        (" : " + el) if el else ""))
    out.append("@enduml")
    return "\n".join(out)
