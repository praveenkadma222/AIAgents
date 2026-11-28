# -*- coding: utf-8 -*-
"""LLM review (any OpenAI-compatible chat-completions endpoint)."""
import json
import os
import urllib.error
import urllib.request

from ..utils.text import rel
from ..core.report import agent_review

SYSTEM_PROMPT = """You are a senior code reviewer for .NET (ASP.NET Core, C#) and Angular \
(TypeScript) enterprise applications. Review the supplied code (a component/service/controller \
plus its dependencies). Produce a markdown review with these sections:
1. Summary — what the code does (2-3 sentences).
2. Findings — numbered list; for each: [severity: critical|high|medium|low|info], file & line \
if visible, the problem, and the fix. Look for: security (SQL injection, XSS, missing auth, \
secrets, unsafe deserialization), null/reference errors, race conditions, memory leaks \
( subscriptions not unsubscribed, IDisposable not disposed), error handling gaps, \
async-blocking (.Result/.Wait), N+1 queries, missing CancellationToken, hardcoded config, \
Angular change-detection and RxJS pitfalls, missing validation.
3. Business rules detected — bullet list of the business conditions you see.
4. Refactoring suggestions — short prioritized list.
Keep it concrete and reference real identifiers from the code. Do not invent code that is \
not shown."""


def llm_review(code_payload, config=None):
    """Call the LLM. Returns None if no API key is set; error text on failure."""
    cfg = config or {}
    api_key = os.environ.get("OPENAI_API_KEY", "")
    if not api_key:
        return None
    base = os.environ.get("OPENAI_BASE_URL",
                          cfg.get("default_base_url", "https://api.openai.com/v1")).rstrip("/")
    model = os.environ.get("OPENAI_MODEL", cfg.get("default_model", "gpt-4o-mini"))
    timeout = cfg.get("timeout_seconds", 120)
    max_chars = cfg.get("max_payload_chars", 60000)
    body = json.dumps({
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": code_payload[:max_chars]},
        ],
        "temperature": 0.2,
    }).encode("utf-8")
    req = urllib.request.Request(
        base + "/chat/completions",
        data=body,
        headers={"Content-Type": "application/json",
                 "Authorization": "Bearer " + api_key},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data["choices"][0]["message"]["content"]
    except urllib.error.HTTPError as e:
        return "LLM call failed (HTTP %d): %s" % (e.code, e.read().decode("utf-8", "replace")[:400])
    except Exception as e:  # noqa: BLE001
        return "LLM call failed: %s" % e


def build_llm_payload(cb, root_snip, dep_rows):
    """Collect the root + top dependency files as a single review payload."""
    by_rel = {rel(cb.root, s.path): s for s in cb.snippets}
    parts = ["REVIEW TARGET: " + root_snip.name + " (" + root_snip.kind + ")",
             "Repository root: " + cb.root, ""]
    files = [(rel(cb.root, root_snip.path), root_snip)]
    for label, rpath, _depth in dep_rows:
        s = by_rel.get(rpath)
        if s and all(f[0] != rpath for f in files):
            files.append((rpath, s))
    for rpath, s in files[:10]:
        parts.append("-" * 70)
        parts.append("FILE: " + rpath + "  [" + s.kind + "]")
        parts.append("\n".join(s.lines[:400]))
    if root_snip.kind == "angular-component":
        tpl = cb.template_of(root_snip)
        if tpl:
            parts.append("-" * 70)
            parts.append("TEMPLATE: " + root_snip.name + " (html)")
            parts.append(tpl[:4000])
    return "\n".join(parts)


def agent_llm(cb, target, config=None):
    """LLM-written review for a target (None if no API key / LLM disabled)."""
    rv = agent_review(cb, target)
    payload = build_llm_payload(cb, rv["snippet"], rv["rows"])
    return llm_review(payload, config)
