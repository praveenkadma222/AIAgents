# -*- coding: utf-8 -*-
"""Dependency tracing: recursive walk of Angular and .NET dependency graphs."""
import os
import re
from collections import OrderedDict

from ..utils.text import rel


class DepTree:
    """Builds a recursive dependency tree for a root snippet."""

    def __init__(self, cb, max_depth=12):
        self.cb = cb
        self.max_depth = max_depth
        self.visited = set()

    def build(self, root_snip):
        self.root = root_snip
        return self._walk(root_snip, 0, root_snip.name)

    def _walk(self, snip, depth, label):
        key = snip.path
        marker = " (already shown)" if key in self.visited else ""
        node = [("%s%s [%s]" % (label, " -> " + snip.name if label != snip.name else "",
                                snip.kind) + marker,
                 rel(self.cb.root, snip.path), depth)]
        if depth >= self.max_depth:
            return node
        if key in self.visited:
            return node
        self.visited.add(key)

        children = []
        if snip.kind.startswith("angular"):
            children.extend(self._ts_deps(snip))
        elif snip.kind.startswith("cs"):
            children.extend(self._cs_deps(snip))

        for child, child_label in children:
            node.extend(self._walk(child, depth + 1, child_label))
        return node

    # -- Angular deps --------------------------------------------------------

    def _ts_deps(self, snip):
        deps = OrderedDict()
        text = snip.text
        base_dir = os.path.dirname(snip.path)

        def add(target, label):
            if target and target.path != snip.path and id(target) not in {id(d) for d in deps.values()}:
                deps[(target.path, target.name)] = (target, label)

        # 1) ES imports -> resolve to indexed files
        for im in re.finditer(r"import\s+[^;]*?from\s+['\"](\.[^'\"]+)['\"]", text):
            full = os.path.normpath(os.path.join(base_dir, im.group(1)))
            for cand in (full, full + ".ts", os.path.join(full, "index.ts")):
                got = self.cb.by_path_lower.get(rel(self.cb.root, cand).lower())
                if got:
                    add(got, "imports")
                    break

        # 2) constructor / inject() DI
        for ctor in re.finditer(r"constructor\s*\(([^)]*)\)", text):
            for pm in re.finditer(r":\s*([A-Za-z_]\w*)", ctor.group(1)):
                svc = self._resolve_ts_name(pm.group(1), snip)
                add(svc, "injects")
        for ij in re.finditer(r"inject\s*\(\s*([A-Za-z_]\w*)\s*\)", text):
            add(self._resolve_ts_name(ij.group(1), snip), "injects")

        # 3) @Input/@Output/event emitters to component types
        for t in re.finditer(r"@(?:Input|Output|ViewChild)\(\)?\s*[^\n]*?:\s*([A-Za-z_]\w*)", text):
            add(self._resolve_ts_name(t.group(1), snip), "binding")

        # 4) template child selectors / pipes / directives
        tpl = self.cb.template_of(snip)
        for sm in re.finditer(r"<([a-z][a-z0-9]*(?:-[a-z0-9]+)+)", tpl):   # custom elements
            comp = self.cb.by_selector.get(sm.group(1))
            if comp:
                add(comp, "child component")
        for pm in re.finditer(r"\|\s*([a-zA-Z][\w]*)", tpl):               # pipes
            for s in self.cb.snippets:
                if s.kind == "angular-pipe" and pm.group(1).lower() in s.name.lower():
                    add(s, "pipe")
                    break

        # 5) NgModule declarations / imports / providers
        if snip.kind == "angular-module":
            for arr_name in ("declarations", "imports", "providers", "bootstrap",
                             "entryComponents", "exports"):
                am = re.search(r"\b" + arr_name + r"\s*:\s*\[([^\]]*)\]", text)
                if am:
                    for ident in re.findall(r"[A-Za-z_]\w*", am.group(1)):
                        add(self._resolve_ts_name(ident, snip), arr_name)
            # legacy lazy-loaded child modules
            for lm in re.finditer(r"loadChildren\s*:\s*['\"]([^'\"]+)#", text):
                add(self.cb._resolve_module_file(snip, lm.group(1), None), "lazy-loads")

        return [(v[0], v[1]) for v in deps.values()]

    def _resolve_ts_name(self, type_name, snip):
        exact = self.cb.by_name.get(type_name.lower())
        if exact:
            return exact[0]
        # same-folder file with that base name
        cand = os.path.join(os.path.dirname(snip.path), type_name + ".ts")
        got = self.cb.by_path_lower.get(rel(self.cb.root, cand).lower())
        if got:
            return got
        # partial class-name match (e.g. "CustomerService" -> customer.service)
        tail = type_name.lower()
        for name, lst in self.cb.by_name.items():
            if tail.endswith(name) or name in tail:
                return lst[0]
        return None

    # -- .NET deps ---------------------------------------------------------------

    def _cs_deps(self, snip):
        deps = OrderedDict()

        def add(target, label):
            if target and target.path != snip.path and (target.path, target.name) not in deps:
                deps[(target.path, target.name)] = (target, label)

        text = snip.text
        # ctor-injected fields: private readonly IFooService _foo;
        for fm in re.finditer(
                r"(?:private|protected)\s+(?:readonly\s+)?([A-Za-z_]\w*)\s+_?\w+\s*(?:;|=)",
                text):
            t = fm.group(1)
            if t in ("string", "int", "bool", "decimal", "double", "DateTime",
                     "Guid", "ILogger", "long", "object", "List", "IEnumerable",
                     "IConfiguration", "IMapper", "HttpClient", "ILogger<"):
                continue
            if t.startswith("I") and t[1:2].isupper():
                add(self.cb.find_impl(t), "injects " + t)
            else:
                got = self.cb.by_name.get(t.lower(), [None])[0]
                add(got, "uses " + t)

        # constructor parameter injection
        for ctor in re.finditer(r"(?:public|protected)\s+\w+\s*\(([^)]*)\)", text[:6000]):
            for pm in re.finditer(r"([A-Za-z_]\w*)\s+\w+\s*(?:,|$)", ctor.group(1)):
                t = pm.group(1)
                if t in ("string", "int", "bool", "decimal", "double"):
                    continue
                if t.startswith("I") and t[1:2].isupper():
                    add(self.cb.find_impl(t), "injects " + t)

        # DbContext / entities used in LINQ
        for dm in re.finditer(r"\b_(\w+)Db(?:Context|Set)?\b|\b(\w+DbContext)\b", text):
            got = self.cb.by_name.get((dm.group(2) or dm.group(1) + "DbContext").lower(), [None])[0]
            add(got, "data access")

        # static/other referenced classes defined in the codebase
        for rm in re.finditer(r"\b([A-Z][A-Za-z0-9]{2,})\b", text):
            got = self.cb.by_name.get(rm.group(1).lower())
            if got and got[0].kind in ("cs-class", "cs-interface", "cs-enum") \
                    and got[0].path != snip.path:
                add(got[0], "references " + rm.group(1))
                if len(deps) > 14:
                    break
        return [(v[0], v[1]) for v in deps.values()]


def format_dep_tree(tree_rows, root_label):
    """Render walk() output as an indented text tree. Rows are (label, relpath, depth)."""
    out = ["DEPENDENCY TREE (text format)", "=" * 60, root_label]
    lines = [root_label]
    for label, rpath, depth in tree_rows[1:]:
        ind = max(0, depth - 1)
        lines.append("  " * ind + "|- " + label + "   (" + rpath + ")")
    return "\n".join(lines)


def tree_edges(rows):
    """DFS rows -> [(parent_relpath, child_relpath, edge_label)]."""
    stack = []
    edges = []
    for label, rpath, depth in rows:
        del stack[depth:]
        if stack:
            parent = stack[-1]
            edge_label = label.split(" -> ")[0] if " -> " in label else ""
            edges.append((parent, rpath, edge_label))
        stack.append(rpath)
    return edges
