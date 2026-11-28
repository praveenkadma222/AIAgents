# -*- coding: utf-8 -*-
"""Business-logic condition extraction: plain text + Mermaid flowchart."""
import re
from collections import OrderedDict

from ..utils.text import rel, truncate
from .diagrams import mermaid_sanitize

COND_PATTERNS = [
    ("if",          re.compile(r"\bif\s*\(([^)]+)")),
    ("else-if",     re.compile(r"\}\s*else\s+if\s*\(([^)]+)")),
    ("switch",      re.compile(r"\bswitch\s*\(([^)]+)\)")),
    ("case",        re.compile(r"\bcase\s+([^:]+):")),
    ("ternary",     re.compile(r"=\s*([^=\n]+?)\s*\?\s*[^:?]+\s*:")),
    ("guard",       re.compile(r"\bif\s*\(([^)]+)\)\s*(?:return|throw)")),
    ("linq-where",  re.compile(r"\.Where\s*\(\s*([^)]+)")),
    ("linq-any",    re.compile(r"\.Any\s*\(\s*([^)]+)")),
    ("js-filter",   re.compile(r"\.filter\s*\(\s*([^)]+)")),
    ("js-find",     re.compile(r"\.find\s*\(\s*([^)]+)")),
    ("ng-if",       re.compile(r"\*ngIf\s*=\s*['\"]([^'\"]+)")),
    ("ng-switch",   re.compile(r"\[ngSwitch\]\s*=\s*['\"]([^'\"]+)")),
    ("validate",    re.compile(r"\b(?:IsValid|Can|Should|Is|Has|Requires)(?:[A-Z]\w*)?\s*(?:==|!=|&&|\|\|)")),
]


def extract_conditions(snip):
    """Conditions found in a snippet's own source lines."""
    return extract_conditions_from_lines(snip.lines)


def extract_conditions_from_lines(lines):
    """Return list of (line_no, kind, condition_text, then_action, else_action, raw)."""
    results = []
    skip_comment = re.compile(r"^\s*(//|\*|/\*)")
    for i, line in enumerate(lines, 1):
        if skip_comment.match(line) or len(line.strip()) == 0:
            continue
        for kind, rx in COND_PATTERNS:
            m = rx.search(line)
            if not m:
                continue
            cond = m.group(1) if m.groups() and m.group(1) else line.strip()
            then_act, else_act = _branch_snippets(lines, i - 1, kind)
            results.append((i, kind, truncate(cond, 100), then_act, else_act, line.strip()))
            break
    return results


def _branch_snippets(lines, zero_based_if_line, kind):
    """Grab the first meaningful line of the then-branch and of the else-branch."""
    def first_body(start):
        for j in range(start, min(start + 6, len(lines))):
            s = lines[j].strip()
            if not s or s in ("{", "}", "};"):
                continue
            return truncate(s, 60)
        return ""
    if kind == "case":
        return first_body(zero_based_if_line + 1), ""
    return first_body(zero_based_if_line + 1), ""


def business_logic_report(cb, root_snip, dep_rows):
    """Plain-text report + Mermaid graph of conditions in root and its deps."""
    by_rel = {rel(cb.root, s.path): s for s in cb.snippets}
    chain = OrderedDict()
    chain[rel(cb.root, root_snip.path)] = root_snip
    for label, rpath, _depth in dep_rows:
        if rpath in by_rel and rpath not in chain:
            chain[rpath] = by_rel[rpath]

    plain = ["BUSINESS LOGIC CONDITIONS (plain text)", "=" * 60]
    mermaid = ["flowchart TD", "    START([Start])"]
    cond_count = 0
    node_ids = []

    for rpath, snip in chain.items():
        sources = [(snip.lines, "")]
        # for Angular components also scan the HTML template
        if snip.kind == "angular-component":
            tpl = cb.template_of(snip)
            if tpl:
                sources.append((tpl.splitlines(), "  (template)"))
        for src_lines, src_note in sources:
            conds = extract_conditions_from_lines(src_lines)
            if not conds:
                continue
            plain.append("")
            plain.append(rpath + "  [" + snip.name + " / " + snip.kind + "]" + src_note)
            plain.append("-" * 60)
            prev_id = None
            for (ln, kind, cond, then_a, else_a, _raw) in conds:
                plain.append("  line %-5d %-9s %s" % (ln, "[" + kind + "]", cond))
                if then_a:
                    plain.append("           then -> %s" % then_a)
                if else_a:
                    plain.append("           else -> %s" % else_a)
                # mermaid
                cond_count += 1
                nid = "C%d" % cond_count
                node_ids.append(nid)
                label = mermaid_sanitize(kind + ": " + cond)
                mermaid.append('    %s{"%s"}' % (nid, label))
                link_from = prev_id if prev_id else "START"
                mermaid.append("    %s -->|%s line %d| %s" % (link_from, snip.name[:28], ln, nid))
                prev_id = nid
    mermaid.append("    END([End])")
    if node_ids:
        mermaid.append("    %s --> END" % node_ids[-1])

    if cond_count == 0:
        return "No business-logic conditions found in the traced files.", ""
    return "\n".join(plain), "\n".join(mermaid)
