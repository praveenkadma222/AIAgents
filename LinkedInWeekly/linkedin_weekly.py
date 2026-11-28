#!/usr/bin/env python3
"""
LinkedIn saved-posts weekly digest agent.

Pipeline:  login (once) -> collect -> summarize -> digests/week-YYYY-Www.md

Usage:
    python linkedin_weekly.py login       # one-time: log in manually, session is saved
    python linkedin_weekly.py collect     # scrape saved posts into data/posts.json
    python linkedin_weekly.py summarize   # write weekly digest(s) with Claude
    python linkedin_weekly.py run         # collect + summarize (use this in cron)

Notes:
- LinkedIn does not show *when* you saved a post, so each post is stamped with the
  date it was first seen. Run weekly and "this week's saved posts" = posts first seen
  this week.
- Document/carousel posts are flagged (is_document). Slide text lives inside a PDF
  viewer, so only the caption, author and link are captured.
- Runs in YOUR logged-in session, at low volume. LinkedIn's terms discourage
  automated scraping; keep it to your own account and occasional runs.
"""
import json
import os
import re
import sys
import time
from datetime import date, datetime
from pathlib import Path

BASE = Path(__file__).parent
DATA_DIR = BASE / "data"
DIGEST_DIR = BASE / "digests"
STATE_FILE = DATA_DIR / "linkedin_state.json"   # saved browser session (keep private!)
POSTS_FILE = DATA_DIR / "posts.json"
SAVED_URL = "https://www.linkedin.com/my-items/saved-posts/"
MODEL = os.environ.get("ANTHROPIC_MODEL", "claude-sonnet-5-5")
MAX_SCROLLS = int(os.environ.get("MAX_SCROLLS", "15"))

DATA_DIR.mkdir(exist_ok=True)
DIGEST_DIR.mkdir(exist_ok=True)


# ---------------------------------------------------------------- storage
def load_posts() -> dict:
    if POSTS_FILE.exists():
        return json.loads(POSTS_FILE.read_text(encoding="utf-8"))
    return {}


def save_posts(posts: dict) -> None:
    POSTS_FILE.write_text(json.dumps(posts, indent=2, ensure_ascii=False), encoding="utf-8")


def iso_week(d: str) -> str:
    y, w, _ = datetime.strptime(d, "%Y-%m-%d").isocalendar()
    return f"{y}-W{w:02d}"


# ---------------------------------------------------------------- login
def login() -> None:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        ctx = browser.new_context()
        page = ctx.new_page()
        page.goto("https://www.linkedin.com/login")
        print("Log in in the browser window (complete any 2FA).")
        input("Press Enter here once you can see your LinkedIn feed... ")
        ctx.storage_state(path=str(STATE_FILE))
        browser.close()
    print(f"Session saved to {STATE_FILE}. Keep this file private.")


# ---------------------------------------------------------------- collect
# Runs in the page. Selector-light on purpose: LinkedIn changes class names often,
# so we anchor on post URLs and walk up to the enclosing list item.
EXTRACT_JS = """
() => {
  const out = new Map();
  const links = document.querySelectorAll(
    'a[href*="/feed/update/"], a[href*="/posts/"], a[href*="urn:li:activity"]'
  );
  links.forEach(a => {
    const url = a.href.split('?')[0];
    if (out.has(url)) return;
    const card = a.closest('li') || a.closest('div[data-chameleon-result-urn]') || a.closest('div');
    if (!card) return;
    const text = (card.innerText || '').trim();
    if (text.length < 40) return;
    const authorEl = card.querySelector('a[href*="/in/"], a[href*="/company/"]');
    const isDoc = !!card.querySelector(
      '[class*="document"], [aria-label*="ocument"], [data-test-id*="document"]'
    ) || /\\bDocument\\b/.test(text.slice(0, 400)) || /\\b\\d+\\s*pages?\\b/i.test(text);
    out.set(url, {
      url,
      author: authorEl ? authorEl.innerText.split('\\n')[0].trim() : '',
      text: text.slice(0, 4000),
      is_document: isDoc,
    });
  });
  return Array.from(out.values());
}
"""


def collect() -> int:
    from playwright.sync_api import sync_playwright

    if not STATE_FILE.exists():
        sys.exit("No saved session. Run: python linkedin_weekly.py login")

    posts = load_posts()
    today = date.today().isoformat()
    new_count = 0

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        ctx = browser.new_context(storage_state=str(STATE_FILE))
        page = ctx.new_page()
        page.goto(SAVED_URL, wait_until="domcontentloaded")
        page.wait_for_timeout(4000)

        if "login" in page.url or "authwall" in page.url or "checkpoint" in page.url:
            browser.close()
            sys.exit("Session expired or LinkedIn asked for a check. Run `login` again.")

        last_height = 0
        for _ in range(MAX_SCROLLS):
            page.mouse.wheel(0, 4000)
            page.wait_for_timeout(1800)
            height = page.evaluate("document.body.scrollHeight")
            if height == last_height:
                break
            last_height = height

        # Optionally click "Show more results" buttons
        for btn in page.query_selector_all("button:has-text('Show more')"):
            try:
                btn.click()
                page.wait_for_timeout(1500)
            except Exception:
                pass

        found = page.evaluate(EXTRACT_JS)
        browser.close()

    for item in found:
        if item["url"] not in posts:
            item["first_seen"] = today
            item["week"] = iso_week(today)
            posts[item["url"]] = item
            new_count += 1

    save_posts(posts)
    print(f"Collected {len(found)} posts on page, {new_count} new. Total stored: {len(posts)}.")
    if not found:
        print("Nothing extracted - LinkedIn's layout may have changed. Check SAVED_URL / EXTRACT_JS.")
    return new_count


# ---------------------------------------------------------------- summarize
PROMPT = """You are my weekly LinkedIn reading assistant.
Below are the LinkedIn posts I saved during {week}. Items marked [DOCUMENT] are
document/carousel posts; only the caption is available, so say so rather than guessing
the slide contents.

Write a markdown digest with:
1. **Week at a glance** - 3-4 sentences on the main themes.
2. **Themes** - group posts by topic. For each post: one-line summary, author, and the link.
3. **Document posts** - a separate short section for [DOCUMENT] items.
4. **Ideas to act on** - up to 5 concrete takeaways or follow-ups.
Be faithful to the text. Do not invent facts that are not in the posts.

POSTS:
{posts}
"""


def summarize(only_week: str | None = None) -> None:
    import anthropic

    posts = load_posts()
    if not posts:
        sys.exit("No posts yet. Run `collect` first.")

    by_week: dict[str, list] = {}
    for p in posts.values():
        by_week.setdefault(p["week"], []).append(p)

    client = anthropic.Anthropic()  # uses ANTHROPIC_API_KEY
    for week, items in sorted(by_week.items()):
        if only_week and week != only_week:
            continue
        out_file = DIGEST_DIR / f"week-{week}.md"
        # Re-generate current week (it may still grow); skip finished weeks already done.
        if out_file.exists() and week != iso_week(date.today().isoformat()):
            continue

        blocks = []
        for i, p in enumerate(items, 1):
            tag = "[DOCUMENT] " if p.get("is_document") else ""
            text = re.sub(r"\n{2,}", "\n", p["text"])
            blocks.append(f"--- Post {i} {tag}---\nAuthor: {p['author']}\nLink: {p['url']}\n{text}")

        msg = client.messages.create(
            model=MODEL,
            max_tokens=3000,
            messages=[{"role": "user", "content": PROMPT.format(week=week, posts="\n\n".join(blocks))}],
        )
        body = msg.content[0].text
        out_file.write_text(f"# LinkedIn saved posts - {week}\n\n{body}\n", encoding="utf-8")
        print(f"Wrote {out_file} ({len(items)} posts)")
        time.sleep(1)


# ---------------------------------------------------------------- main
def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "run"
    if cmd == "login":
        login()
    elif cmd == "collect":
        collect()
    elif cmd == "summarize":
        summarize(sys.argv[2] if len(sys.argv) > 2 else None)
    elif cmd == "run":
        collect()
        summarize()
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
