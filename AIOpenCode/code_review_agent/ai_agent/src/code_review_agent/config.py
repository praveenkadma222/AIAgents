"""Configuration loader.

Reads ``config/agent_config.json`` from the project root (two levels above
``src/code_review_agent``). Falls back to built-in defaults when the file is
missing or malformed.
"""
import json
import os

DEFAULTS = {
    "defaults": {
        "repo_root": "",
        "reports_dir": "outputs/reports",
        "max_depth": 12,
    },
    "llm": {
        "default_base_url": "https://api.openai.com/v1",
        "default_model": "gpt-4o-mini",
        "timeout_seconds": 120,
        "max_payload_chars": 60000,
    },
}

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def deep_merge(base, override):
    out = dict(base)
    for k, v in (override or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def load_config(path=None):
    if path is None:
        path = os.path.join(PROJECT_ROOT, "config", "agent_config.json")
    data = {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError):
        pass
    return deep_merge(DEFAULTS, data)
