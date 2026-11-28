# -*- coding: utf-8 -*-
"""Repository indexing: snippet extraction, symbol lookup, route discovery."""
import os
import re
from collections import OrderedDict

from ..utils.text import balanced_block, die, find_files, read_text, rel


class Snippet:
    __slots__ = ("path", "name", "kind", "text", "lines")

    def __init__(self, path, name, kind, text):
        self.path = path
        self.name = name
        self.kind = kind          # angular-component | angular-service | angular-pipe |
                                  # angular-directive | angular-module | ts-file |
                                  # cs-class | cs-interface | cs-controller | cs-enum
        self.text = text
        self.lines = text.splitlines()


class Codebase:
    """Indexes a repository (mixed .NET + Angular or either one)."""

    TS_EXTS = {".ts", ".html"}
    CS_EXTS = {".cs"}

    def __init__(self, root):
        self.root = os.path.abspath(root)
        self.snippets = []                 # list[Snippet]
        self.by_name = {}                  # lower(name) -> [Snippet]
        self.by_selector = {}              # angular selector -> Snippet
        self.by_path_lower = {}            # rel path lower -> Snippet
        self.angular_routes = []           # list of route dicts
        self.api_routes = []               # (fullRoute, controller, action, verb, snip)
        self.has_angular = False
        self.has_dotnet = False
        self.build()

    # ---- construction ----------------------------------------------------

    def build(self):
        if not os.path.isdir(self.root):
            die("not a directory: " + self.root)

        ts_files = find_files(self.root, self.TS_EXTS)
        cs_files = find_files(self.root, self.CS_EXTS)

        for p in ts_files:
            text = read_text(p)
            if not text:
                continue
            self._index_ts(p, text)
        for p in cs_files:
            text = read_text(p)
            if not text:
                continue
            self._index_cs(p, text)

        # html templates that were not picked up by templateUrl (inline ones are)
        self._resolve_templates(ts_files)
        self._parse_angular_routes()
        self._parse_api_routes()

    def _add(self, snip):
        self.snippets.append(snip)
        self.by_name.setdefault(snip.name.lower(), []).append(snip)
        self.by_path_lower[rel(self.root, snip.path).lower()] = snip

    def _index_ts(self, path, text):
        # decorator + class pairs
        for m in re.finditer(r"@(Component|Directive|Injectable|Pipe|NgModule)\b", text):
            kind_map = {
                "Component": "angular-component",
                "Directive": "angular-directive",
                "Injectable": "angular-service",
                "Pipe": "angular-pipe",
                "NgModule": "angular-module",
            }
            deco_end = text.find("(", m.end())
            if deco_end == -1:
                continue
            block, _ = balanced_block(text, deco_end)
            cls = re.search(r"export\s+(?:abstract\s+)?class\s+(\w+)", text[m.end():m.end() + 1500])
            if not cls:
                cls = re.search(r"class\s+(\w+)", text[m.end():m.end() + 1500])
            name = cls.group(1) if cls else os.path.splitext(os.path.basename(path))[0]
            snip = Snippet(path, name, kind_map[m.group(1)], text)
            self._add(snip)
            self.has_angular = True
            if m.group(1) in ("Component", "Directive", "Pipe"):
                sel = re.search(r"selector\s*:\s*['\"`]([^'\"`]+)['\"`]", block or "")
                if sel:
                    self.by_selector[sel.group(1)] = snip

        # non-decorated ts (guards, resolvers, plain helpers, routing files)
        if not re.search(r"@(Component|Directive|Injectable|Pipe|NgModule)\b", text):
            cls = re.search(r"export\s+(?:abstract\s+)?class\s+(\w+)", text)
            if cls:
                self._add(Snippet(path, cls.group(1), "ts-file", text))
            elif re.search(r"\bRoutes\b", text) or re.search(r"export\s+(const|function)", text):
                nm = re.search(r"export\s+(?:const|function)\s+(\w+)", text)
                label = nm.group(1) if nm else os.path.splitext(os.path.basename(path))[0]
                self._add(Snippet(path, label, "ts-file", text))

    def _index_cs(self, path, text):
        for m in re.finditer(r"(?:\[([^\]]*)\]\s*)*(?:public\s+|internal\s+|partial\s+)*(class|interface|enum)\s+(\w+)", text):
            kind_word, name = m.group(2), m.group(3)
            attrs = m.group(1) or ""
            is_controller = (kind_word == "class" and
                             (name.endswith("Controller") or "ApiController" in text[:2000] or
                              "controller" in attrs.lower()))
            if is_controller:
                kind = "cs-controller"
            elif kind_word == "class":
                kind = "cs-class"
            elif kind_word == "interface":
                kind = "cs-interface"
            else:
                kind = "cs-enum"
            self._add(Snippet(path, name, kind, text))
            self.has_dotnet = True
            if kind == "cs-controller":
                self.has_dotnet = True

    def _resolve_templates(self, ts_files):
        """Cache external template HTML (used by the dependency/logic walkers)."""
        self._html_cache = {}
        for p in ts_files:
            if p.lower().endswith(".html"):
                self._html_cache[os.path.abspath(p).lower()] = read_text(p)

    def template_of(self, comp_snip):
        """Return inline template text or external template text for a component."""
        inline = re.search(r"template\s*:\s*[`'\"](.*?)[`'\"]\s*,?\s*\n", comp_snip.text, re.S)
        if inline:
            return inline.group(1)
        mu = re.search(r"templateUrl\s*:\s*['\"`]([^'\"`]+)['\"`]", comp_snip.text)
        if mu:
            url = mu.group(1).split("?")[0]
            full = os.path.normpath(os.path.join(os.path.dirname(comp_snip.path), url))
            return self._html_cache.get(full.lower(), read_text(full))
        # convention: same basename .html next to the .ts
        guess = os.path.splitext(comp_snip.path)[0] + ".html"
        return self._html_cache.get(guess.lower(), read_text(guess) if os.path.exists(guess) else "")

    def styles_of(self, comp_snip):
        mu = re.search(r"styleUrls\s*:\s*\[([^\]]*)\]", comp_snip.text)
        out = []
        if mu:
            for q in re.finditer(r"['\"`]([^'\"`]+)['\"`]", mu.group(1)):
                full = os.path.normpath(os.path.join(os.path.dirname(comp_snip.path), q.group(1)))
                out.append(rel(self.root, full))
        return out

    # ---- route discovery ---------------------------------------------------

    def _parse_angular_routes(self):
        for s in self.snippets:
            if not s.path.endswith(".ts"):
                continue
            if "Routes" not in s.text and "route" not in s.path.lower():
                continue
            for rm in re.finditer(r"path\s*:\s*['\"]([^'\"]*)['\"]", s.text):
                path_val = rm.group(1)
                window = s.text[rm.start():rm.start() + 700]
                entry = {"path": path_val, "component": None, "module": None,
                         "module_name": None, "src": s}
                cm = re.search(r"component\s*:\s*(\w+)", window)
                lcm = re.search(
                    r"loadComponent\s*:\s*\(\)\s*=>\s*import\(\s*['\"]([^'\"]+)['\"]\s*\)"
                    r"(?:\.then\(\s*\w+\s*=>\s*\w+\.(\w+)\))?", window)
                if cm:
                    entry["component"] = cm.group(1)
                elif lcm:
                    entry["component"] = lcm.group(2) or \
                        os.path.splitext(os.path.basename(lcm.group(1)))[0]
                # loadChildren: arrow-import style or legacy './path#Module' style
                lm = re.search(
                    r"loadChildren\s*:\s*\(\)\s*=>\s*import\(\s*['\"]([^'\"]+)['\"]\s*\)"
                    r"(?:\.then\(\s*\w+\s*=>\s*\w+\.(\w+)\))?", window)
                if not lm:
                    lm = re.search(r"loadChildren\s*:\s*['\"]([^'\"]+)#", window)
                if lm:
                    entry["module"] = lm.group(1)
                    entry["module_name"] = lm.group(2)
                if entry["component"] or entry["module"]:
                    self.angular_routes.append(entry)

    def _resolve_module_file(self, route_src, import_path, mod_class):
        """Resolve a lazy-loaded NgModules file (import path relative to the
        routing file, optional exported class name)."""
        if mod_class:
            lst = self.by_name.get(mod_class.lower())
            if lst and lst[0].kind == "angular-module":
                return lst[0]
        if route_src is not None and import_path:
            base_dir = os.path.dirname(route_src.path)
            full = os.path.normpath(os.path.join(base_dir, import_path.split("#")[0]))
            for cand in (full, full + ".ts", os.path.join(full, "index.ts")):
                got = self.by_path_lower.get(rel(self.root, cand).lower())
                if got:
                    if got.kind == "angular-module" or mod_class:
                        return got
                    # file found but not indexed as a module; look for module class in it
                    for s2 in self.snippets:
                        if s2.path == got.path and s2.kind == "angular-module":
                            return s2
                    return got
        # last resort: any NgModule whose name ends with the import file name
        if import_path:
            base = os.path.splitext(os.path.basename(import_path.split("#")[0]))[0]
            for s2 in self.snippets:
                if s2.kind == "angular-module" and base.lower() in os.path.basename(s2.path).lower():
                    return s2
        return None

    def _parse_api_routes(self):
        for s in self.snippets:
            if s.kind != "cs-controller":
                continue
            cls_route = re.search(r'\[Route\(\s*"([^"]*)"', s.text)
            base = cls_route.group(1) if cls_route else ""
            if "[controller]" in base.lower():
                base = base.replace("[controller]", s.name.replace("Controller", ""))
            for am in re.finditer(r'\[Http(Get|Post|Put|Delete|Patch)(?:\(\s*(?:"([^"]*)")?\s*\))?\]', s.text):
                verb, sub = am.group(1).upper(), am.group(2) or ""
                action = re.search(r"(?:public|async).*?\s(\w+)\s*\(", s.text[am.end():am.end() + 300])
                self.api_routes.append(("/" + (base.strip("/") + ("/" + sub if sub else "")).strip("/"),
                                        s.name, action.group(1) if action else "?", verb, s))

    # ---- lookup ------------------------------------------------------------

    def lookup(self, query):
        """Resolve a component / service / controller / file / route name."""
        q = query.strip().strip("/")
        ql = q.lower()

        # 1. Angular route (eager component or lazy module)
        for entry in self.angular_routes:
            if ("/" + entry["path"]).rstrip("/") == ("/" + ql.strip("/")) or entry["path"] == q:
                if entry["component"]:
                    got = self.lookup(entry["component"])
                    if got and got[0]:
                        return got[0], "route:" + entry["path"]
                if entry["module"]:
                    ms = self._resolve_module_file(entry["src"], entry["module"], entry["module_name"])
                    if ms:
                        return ms, "route:" + entry["path"] + " (lazy module)"
        # 2. Web API route
        for full, ctrl, action, verb, s in self.api_routes:
            if ("/" + full.lstrip("/")).lower() == ("/" + ql.strip("/")).lower():
                return s, "route:" + verb + " /" + full.lstrip("/")
            if action.lower() == ql:
                return s, "action:" + action
        # 3. exact file name
        for pl, snip in self.by_path_lower.items():
            base = os.path.splitext(os.path.basename(pl))[0].lower()
            if ql in (pl, base) or ql == base.split(".")[0]:
                return snip, "file:" + rel(self.root, snip.path)
        # 4. class / component name (exact, then partial)
        got = self.by_name.get(ql.replace(".component", "").replace(".service", "")
                               .replace(".controller", "").replace("controller", "").strip("."))
        if got:
            return got[0], "name"
        for name, lst in self.by_name.items():
            if ql in name:
                return lst[0], "name~" + name
        # 5. angular selector
        if q in self.by_selector:
            return self.by_selector[q], "selector"
        return None, None

    def find_impl(self, iface_name):
        """Find a class implementing the interface (suffix 'I' removed)."""
        cands = []
        impl_name = iface_name
        if iface_name.startswith("I") and len(iface_name) > 1 and iface_name[1].isupper():
            impl_name = iface_name[1:]
        for s in self.snippets:
            if s.kind in ("cs-class", "cs-controller") and re.search(
                    r"class\s+" + re.escape(s.name) + r"\b[^{]*\b" + re.escape(iface_name) + r"\b",
                    s.text[:4000]):
                cands.append(s)
        if cands:
            return cands[0]
        return self.by_name.get(impl_name.lower(), [None])[0]


def list_routes(cb):
    """Human-readable listing of every discovered Angular + Web API route."""
    lines = ["DISCOVERED ROUTES", "=" * 60]
    if cb.angular_routes:
        lines.append("")
        lines.append("Angular routes:")
        for entry in cb.angular_routes:
            what = entry["component"]
            if not what:
                what = (entry["module_name"] or os.path.basename(entry["module"] or "?")
                        + " (lazy)")
            lines.append("  /%-28s -> %s   (%s)" %
                         (entry["path"], what, rel(cb.root, entry["src"].path)))
    if cb.api_routes:
        lines.append("")
        lines.append("ASP.NET API routes:")
        for full, ctrl, action, verb, s in cb.api_routes:
            lines.append("  %-6s %-40s -> %s.%s   (%s)" %
                         (verb, full, ctrl, action, rel(cb.root, s.path)))
    if len(lines) == 2:
        lines.append("  (none found)")
    return "\n".join(lines)
