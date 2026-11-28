# -*- coding: utf-8 -*-
"""Shared text / filesystem helpers (stdlib only)."""
import os
import sys


def die(msg):
    print("ERROR: " + msg)
    sys.exit(1)


def read_text(path):
    """Read a text file tolerantly (any encoding)."""
    for enc in ("utf-8", "utf-8-sig", "latin-1"):
        try:
            with open(path, "r", encoding=enc) as f:
                return f.read()
        except (UnicodeDecodeError, UnicodeError):
            continue
        except OSError:
            return ""
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def rel(base, path):
    """Relative path with forward slashes (stable across OSes / reports)."""
    try:
        return os.path.relpath(path, base).replace("\\", "/")
    except ValueError:
        return path.replace("\\", "/")


def find_files(root, exts, skip_dirs=None):
    """Recursively collect files with the given extensions, skipping noise dirs."""
    if skip_dirs is None:
        skip_dirs = {"node_modules", ".git", "bin", "obj", "dist",
                     ".angular", ".vs", "packages", "TestResults",
                     ".vscode", "coverage", ".next", "wwwroot"}
    out = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in skip_dirs]
        for name in filenames:
            if os.path.splitext(name)[1].lower() in exts:
                out.append(os.path.join(dirpath, name))
    return out


def balanced_block(text, start_idx, open_ch="{", close_ch="}"):
    """Return the substring of a balanced {...} block starting at start_idx (which
    should point at open_ch). Returns (block, end_index) or (None, start_idx)."""
    depth = 0
    for i in range(start_idx, min(len(text), start_idx + 20000)):
        c = text[i]
        if c == open_ch:
            depth += 1
        elif c == close_ch:
            depth -= 1
            if depth == 0:
                return text[start_idx:i + 1], i + 1
    return None, start_idx


def truncate(s, n=90):
    s = " ".join(str(s).split())
    return s if len(s) <= n else s[:n - 3] + "..."
