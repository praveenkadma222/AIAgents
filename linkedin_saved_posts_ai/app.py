from __future__ import annotations

import json
import os
import re
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import pandas as pd
import streamlit as st
from dateutil import parser as date_parser
from groq import Groq

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)
POSTS_FILE = DATA_DIR / "posts.json"
SESSION_FILE = DATA_DIR / "linkedin_state.json"
SAVED_URL = "https://www.linkedin.com/my-items/saved-posts/"
DEFAULT_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")

st.set_page_config(page_title="LinkedIn Saved Posts AI Reader", page_icon="🔖", layout="wide")

st.markdown("""
<style>
.block-container {padding-top: 1.5rem; padding-bottom: 2rem; max-width: 1450px;}
.hero {padding: 1.35rem 1.5rem; border-radius: 18px;
       background: linear-gradient(115deg,#102a43,#176b87); color: white; margin-bottom: 1rem;}
.hero h1 {color:white; margin:0 0 .35rem 0; font-size:2rem;}
.hero p {color:#dcecf4; margin:0;}
.post-card {border:1px solid rgba(128,128,128,.28); border-radius:14px;
            padding:14px 16px; margin:10px 0;}
.small-muted {color:gray; font-size:.85rem;}
div[data-testid="stMetric"] {border:1px solid rgba(128,128,128,.2); padding:12px; border-radius:12px;}
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="hero">
  <h1>🔖 LinkedIn Saved Posts AI Reader</h1>
  <p>Collect your saved posts, explore them by date, chat with your reading library, and export a complete Word digest — powered by Groq.</p>
</div>
""", unsafe_allow_html=True)


def load_posts() -> dict[str, dict[str, Any]]:
    if not POSTS_FILE.exists():
        return {}
    try:
        data = json.loads(POSTS_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (json.JSONDecodeError, OSError):
        st.error("Could not read data/posts.json. Please check the file.")
        return {}


def save_posts(posts: dict[str, dict[str, Any]]) -> None:
    DATA_DIR.mkdir(exist_ok=True)
    POSTS_FILE.write_text(json.dumps(posts, ensure_ascii=False, indent=2), encoding="utf-8")


def get_groq_client() -> Groq:
    key = st.session_state.get("groq_key") or os.getenv("GROQ_API_KEY")
    if not key:
        raise RuntimeError("Add your Groq API key in the sidebar.")
    return Groq(api_key=key)


def groq_answer(messages: list[dict[str, str]], model: str) -> str:
    client = get_groq_client()
    response = client.chat.completions.create(
        model=model,
        messages=messages,
        temperature=0.2,
        max_completion_tokens=5000,
    )
    return response.choices[0].message.content or "The model returned an empty response."


def collect_saved_posts(max_scrolls: int = 20) -> tuple[int, int, str]:
    """Collect visible saved-post cards using the user's own logged-in browser session."""
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise RuntimeError("Playwright is missing. Install requirements and run `playwright install chromium`.") from exc

    if not SESSION_FILE.exists():
        raise RuntimeError("LinkedIn session not found. Use **Connect LinkedIn** in the sidebar first.")

    posts = load_posts()
    today = date.today().isoformat()
    found: list[dict[str, Any]] = []

    extract_js = r"""
    () => {
      const out = new Map();
      const links = document.querySelectorAll(
        'a[href*="/feed/update/"], a[href*="/posts/"], a[href*="urn:li:activity"]'
      );
      links.forEach(a => {
        const url = a.href.split('?')[0];
        if (!url || out.has(url)) return;
        let card = a.closest('li') || a.closest('[data-chameleon-result-urn]') ||
                   a.closest('div.feed-shared-update-v2') || a.parentElement?.parentElement?.parentElement;
        if (!card) return;
        const text = (card.innerText || '').trim();
        if (text.length < 30) return;
        const authorEl = card.querySelector('a[href*="/in/"], a[href*="/company/"]');
        const isDoc = !!card.querySelector('[class*="document"], [aria-label*="ocument"], [data-test-id*="document"]')
          || /\bDocument\b/.test(text.slice(0, 500)) || /\b\d+\s*pages?\b/i.test(text);
        const images = Array.from(card.querySelectorAll('img')).map(img => {
          const rect = img.getBoundingClientRect();
          const sources = [
            img.currentSrc,
            img.getAttribute('data-delayed-url'),
            img.getAttribute('data-src'),
            img.getAttribute('src')
          ].filter(Boolean);
          return {
            src: sources.find(src => src.startsWith('https://media.licdn.com/')) || '',
            alt: img.alt || '',
            className: typeof img.className === 'string' ? img.className : '',
            width: Math.max(img.naturalWidth, rect.width),
            height: Math.max(img.naturalHeight, rect.height)
          };
        }).filter(img =>
          img.src.startsWith('https://media.licdn.com/') &&
          img.width >= 80 && img.height >= 80 &&
          !/profile|avatar|logo|icon/i.test(`${img.src} ${img.alt} ${img.className}`)
        ).map(img => img.src).filter((src, index, all) => all.indexOf(src) === index).slice(0, 10);
        out.set(url, {
          url,
          author: authorEl ? authorEl.innerText.split('\n')[0].trim() : 'Unknown author',
          text: text.slice(0, 12000),
          is_document: isDoc,
          images
        });
      });
      return Array.from(out.values());
    }
    """

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(storage_state=str(SESSION_FILE))
        page = context.new_page()
        page.goto(SAVED_URL, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(5000)

        if any(x in page.url.lower() for x in ("login", "authwall", "checkpoint")):
            browser.close()
            raise RuntimeError("LinkedIn session expired or requires verification. Reconnect LinkedIn.")

        # Expand post captions where LinkedIn exposes a See more control.
        for _ in range(max_scrolls):
            try:
                buttons = page.get_by_text(re.compile(r"see more", re.I))
                count = min(buttons.count(), 30)
                for i in range(count):
                    try:
                        buttons.nth(i).click(timeout=700)
                    except Exception:
                        pass
            except Exception:
                pass
            page.mouse.wheel(0, 3500)
            page.wait_for_timeout(1300)
            found = page.evaluate(extract_js)
            if len(found) == 0:
                continue
            # Keep scrolling until the page height stops growing.
            height = page.evaluate("document.body.scrollHeight")
            if "_last_height" not in locals():
                _last_height = 0
            if height == _last_height:
                break
            _last_height = height

        found = page.evaluate(extract_js)
        browser.close()

    new_count = 0
    updated_count = 0
    for item in found:
        url = item["url"]
        if url in posts:
            was_updated = False
            old_text = posts[url].get("text", "")
            if len(item.get("text", "")) > len(old_text):
                posts[url]["text"] = item["text"]
                posts[url]["author"] = item.get("author") or posts[url].get("author", "")
                was_updated = True
            if item.get("images") and item["images"] != posts[url].get("images", []):
                posts[url]["images"] = item["images"]
                was_updated = True
            if was_updated:
                posts[url]["last_refreshed"] = today
                updated_count += 1
            continue
        item["first_seen"] = today
        item["captured_at"] = datetime.now().isoformat(timespec="seconds")
        item["is_document"] = bool(item.get("is_document"))
        item["images"] = item.get("images", [])
        posts[url] = item
        new_count += 1

    save_posts(posts)
    return new_count, updated_count, f"Found {len(found)} saved-post cards. {new_count} new, {updated_count} refreshed; {len(posts)} stored in total."


def connect_linkedin() -> str:
    """Open a visible browser for the user to sign in; save Playwright storage state."""
    try:
        from playwright.sync_api import TimeoutError as PlaywrightTimeoutError, sync_playwright
    except ImportError as exc:
        raise RuntimeError("Install Playwright and Chromium first.") from exc

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        try:
            context = browser.new_context()
            page = context.new_page()
            page.goto(SAVED_URL, wait_until="domcontentloaded")
            st.info("A browser window has opened. Sign in and complete any verification there. The app will continue automatically.")
            try:
                page.wait_for_function(
                    """() => {
                      const path = window.location.pathname.toLowerCase();
                      return !["/login", "authwall", "checkpoint"].some(part => path.includes(part));
                    }""",
                    timeout=300_000,
                )
            except PlaywrightTimeoutError as exc:
                raise RuntimeError(
                    "LinkedIn sign-in was not detected within 5 minutes. Complete sign-in in the browser, then try again."
                ) from exc
            context.storage_state(path=str(SESSION_FILE))
        finally:
            browser.close()
    return "LinkedIn session saved locally. Keep data/linkedin_state.json private."


def parse_natural_date_range(query: str, available_dates: list[date]) -> tuple[date | None, date | None]:
    """Small deterministic parser for common chat date requests."""
    q = query.lower()
    today = date.today()
    if "this week" in q or "this week's" in q:
        start = today - timedelta(days=today.weekday())
        return start, today
    if "last week" in q or "previous week" in q:
        start = today - timedelta(days=today.weekday() + 7)
        return start, start + timedelta(days=6)
    if "this month" in q:
        return today.replace(day=1), today
    if "last month" in q or "previous month" in q:
        end = today.replace(day=1) - timedelta(days=1)
        return end.replace(day=1), end
    if "last 7 days" in q or "past 7 days" in q:
        return today - timedelta(days=6), today
    if "last 30 days" in q or "past 30 days" in q:
        return today - timedelta(days=29), today

    # "from 2026-11-01 to 2026-11-20" / "between Nov 1 and Nov 20"
    iso_dates = re.findall(r"\b20\d{2}-\d{1,2}-\d{1,2}\b", query)
    if len(iso_dates) >= 2:
        try:
            return date.fromisoformat(iso_dates[0]), date.fromisoformat(iso_dates[1])
        except ValueError:
            pass

    if available_dates:
        if "all time" in q or "all saved" in q or "everything" in q:
            return min(available_dates), max(available_dates)
    return None, None


def posts_dataframe(posts: dict[str, dict[str, Any]]) -> pd.DataFrame:
    rows = []
    for url, p in posts.items():
        raw_date = p.get("first_seen") or p.get("date") or ""
        try:
            parsed = date.fromisoformat(raw_date[:10])
        except (ValueError, TypeError):
            parsed = None
        rows.append({
            "date": parsed,
            "author": p.get("author") or "Unknown author",
            "text": p.get("text") or "",
            "images": p.get("images") if isinstance(p.get("images"), list) else [],
            "url": url,
            "is_document": bool(p.get("is_document")),
        })
    return pd.DataFrame(rows, columns=["date", "author", "text", "images", "url", "is_document"])


def select_posts(df: pd.DataFrame, start: date | None, end: date | None, search: str = "") -> pd.DataFrame:
    result = df.copy()
    if start:
        result = result[result["date"].notna() & (result["date"] >= start)]
    if end:
        result = result[result["date"].notna() & (result["date"] <= end)]
    if search.strip():
        term = search.strip().lower()
        result = result[
            result["text"].str.lower().str.contains(term, na=False)
            | result["author"].str.lower().str.contains(term, na=False)
        ]
    return result.sort_values("date", ascending=False, na_position="last")


def build_post_context(df: pd.DataFrame, max_chars: int = 65000) -> str:
    chunks = []
    used = 0
    for idx, row in df.iterrows():
        block = (
            f"POST {idx + 1}\nDate first seen: {row['date']}\nAuthor: {row['author']}\n"
            f"Document/carousel detected: {row['is_document']}\nURL: {row['url']}\n"
            f"Captured post text:\n{row['text']}\n"
        )
        if used + len(block) > max_chars:
            chunks.append("[Context truncated: not all selected posts fit in one model request.]")
            break
        chunks.append(block)
        used += len(block)
    return "\n\n---\n\n".join(chunks)


def create_docx(df: pd.DataFrame, title: str, ai_summary: str = "") -> bytes:
    from docx import Document
    from docx.shared import Inches, Pt

    doc = Document()
    section = doc.sections[0]
    section.top_margin = Inches(0.65)
    section.bottom_margin = Inches(0.65)
    doc.add_heading(title, 0)
    doc.add_paragraph(f"Generated: {datetime.now().strftime('%d %b %Y, %I:%M %p')}")
    doc.add_paragraph(f"Posts included: {len(df)}")
    if ai_summary.strip():
        doc.add_heading("AI reading summary", level=1)
        # Basic Markdown-friendly paragraphs.
        for line in ai_summary.splitlines():
            if line.strip():
                doc.add_paragraph(line.strip())
    doc.add_page_break()
    doc.add_heading("Saved posts — captured text", level=1)
    for i, (_, row) in enumerate(df.iterrows(), 1):
        doc.add_heading(f"{i}. {row['author']}", level=2)
        doc.add_paragraph(f"First seen: {row['date']}")
        if row["is_document"]:
            doc.add_paragraph("Document/carousel detected. Captured text below may include the post caption, but not necessarily the text embedded in slides.")
        doc.add_paragraph(str(row["text"] or "[No text captured]"))
        doc.add_paragraph(f"Post link: {row['url']}")
        if i < len(df):
            doc.add_paragraph("—" * 35)
    import io
    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


# Sidebar: credentials and collection controls
with st.sidebar:
    st.header("⚙️ Settings")
    st.caption("Local, personal-use workflow")
    groq_key = st.text_input("Groq API key", type="password", value=os.getenv("GROQ_API_KEY", ""), help="Stored only in this Streamlit session unless you configure an environment variable.")
    if groq_key:
        st.session_state["groq_key"] = groq_key
    model = st.text_input("Groq model", value=DEFAULT_MODEL)
    st.divider()
    st.subheader("LinkedIn connection")
    if SESSION_FILE.exists():
        st.success("Saved LinkedIn browser session found")
    else:
        st.warning("LinkedIn is not connected")
    if st.button("🔐 Connect LinkedIn", use_container_width=True):
        try:
            with st.spinner("Waiting for you to finish LinkedIn sign-in..."):
                message = connect_linkedin()
            with st.spinner("Collecting your saved posts..."):
                _, _, collection_message = collect_saved_posts()
            st.success(f"{message} {collection_message}")
        except Exception as e:
            st.error(str(e))
    if st.button("⬇️ Collect saved posts now", use_container_width=True, type="primary"):
        try:
            with st.spinner("Opening your saved-posts page and collecting visible post cards..."):
                new_n, updated_n, message = collect_saved_posts()
            st.success(message)
        except Exception as e:
            st.error(str(e))
    st.caption("For weekly collection, schedule `python collect_weekly.py` with Windows Task Scheduler. LinkedIn may change its UI; review collection results.")

posts = load_posts()
df_all = posts_dataframe(posts)
valid_dates = [d for d in df_all["date"].dropna().tolist()]

# Main dashboard
if posts:
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Saved posts captured", len(df_all))
    c2.metric("Document / carousel", int(df_all["is_document"].sum()))
    c3.metric("Unique authors", int(df_all["author"].nunique()))
    c4.metric("Latest first-seen date", str(max(valid_dates)) if valid_dates else "—")
else:
    st.info("No saved posts are stored yet. Connect LinkedIn, then click **Collect saved posts now**.")

tab_library, tab_chat, tab_export = st.tabs(["📚 Post library", "💬 Ask your posts", "📄 Reading document"])

with tab_library:
    st.subheader("Browse saved posts")
    if not df_all.empty:
        f1, f2, f3 = st.columns([1, 1, 1.3])
        default_start = min(valid_dates) if valid_dates else date.today()
        default_end = max(valid_dates) if valid_dates else date.today()
        with f1:
            start_date = st.date_input("From", value=default_start)
        with f2:
            end_date = st.date_input("To", value=default_end)
        with f3:
            search_term = st.text_input("Search author or post text")
        docs_only = st.checkbox("Only document / carousel posts")
        filtered = select_posts(df_all, start_date, end_date, search_term)
        if docs_only:
            filtered = filtered[filtered["is_document"]]
        st.caption(f"Showing {len(filtered)} of {len(df_all)} posts. Date is the first date this app observed the saved post, not LinkedIn's original save date.")
        for _, row in filtered.iterrows():
            with st.expander(f"{row['date'] or 'Date unknown'} · {row['author']} · {'📑' if row['is_document'] else '📝'}"):
                st.write(row["text"])
                for image_number, image_url in enumerate(row["images"], 1):
                    if isinstance(image_url, str) and image_url.startswith("https://media.licdn.com/"):
                        st.image(image_url, caption=f"Post image {image_number}", use_container_width=True)
                st.link_button("Open LinkedIn post", row["url"])
    else:
        st.write("Your saved-post library will appear here after collection.")

with tab_chat:
    st.subheader("Chat with your saved-post library")
    st.caption("Ask for a weekly digest, a date range, themes, action items, or questions about the captured post text.")
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []
    for message in st.session_state.chat_history:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    prompt = st.chat_input("Example: Summarize posts from last week, or what did I save about AI agents?")
    if prompt:
        st.session_state.chat_history.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)

        available = [d for d in valid_dates if d]
        chat_start, chat_end = parse_natural_date_range(prompt, available)
        # Date intent from chat overrides the date controls. Otherwise search all stored posts.
        chat_df = select_posts(df_all, chat_start, chat_end) if chat_start or chat_end else df_all.copy()
        if chat_df.empty:
            answer = "I couldn't find saved posts in that date range. Try another date range or collect more posts."
        else:
            context = build_post_context(chat_df)
            system = (
                "You are a careful LinkedIn saved-post reading assistant. Answer only from the supplied captured posts. "
                "Do not invent slide contents, facts, authors, or dates. If a document/carousel is flagged, explain that "
                "only captured post text is available unless slide text appears in the supplied content. Cite relevant "
                "post numbers and include their URLs when useful. Be clear when context is truncated."
            )
            user_content = (
                f"User question: {prompt}\n\nSelected post count: {len(chat_df)}\n"
                f"Selected date range: {chat_start or 'all'} to {chat_end or 'all'}\n\n"
                f"POST LIBRARY:\n{context}"
            )
            try:
                with st.chat_message("assistant"):
                    with st.spinner("Reading your saved posts with Groq..."):
                        answer = groq_answer(
                            [{"role": "system", "content": system}, {"role": "user", "content": user_content}],
                            model,
                        )
                    st.markdown(answer)
            except Exception as e:
                answer = f"Groq request failed: {e}"
                with st.chat_message("assistant"):
                    st.error(answer)
        if not chat_df.empty and "answer" in locals():
            st.session_state.chat_history.append({"role": "assistant", "content": answer})
        elif chat_df.empty:
            with st.chat_message("assistant"):
                st.markdown(answer)
            st.session_state.chat_history.append({"role": "assistant", "content": answer})

with tab_export:
    st.subheader("Create a complete reading document")
    st.write("Choose a date range. The Word file contains the AI summary (optional) followed by the captured text of every selected post, author, first-seen date and LinkedIn link.")
    if not df_all.empty:
        e1, e2 = st.columns(2)
        with e1:
            export_start = st.date_input("Document from", value=min(valid_dates) if valid_dates else date.today(), key="export_start")
        with e2:
            export_end = st.date_input("Document to", value=max(valid_dates) if valid_dates else date.today(), key="export_end")
        export_df = select_posts(df_all, export_start, export_end)
        st.info(f"{len(export_df)} posts will be included.")
        include_summary = st.checkbox("Generate Groq summary at the beginning", value=True)
        if st.button("✨ Prepare Word document", type="primary", disabled=export_df.empty):
            summary = ""
            if include_summary:
                try:
                    with st.spinner("Generating reading summary with Groq..."):
                        context = build_post_context(export_df)
                        summary = groq_answer(
                            [
                                {"role": "system", "content": "Create a faithful reading digest from the supplied LinkedIn post text. Include key themes, post-by-post summaries, document/carousel caveats, and actionable ideas. Do not invent details."},
                                {"role": "user", "content": context},
                            ],
                            model,
                        )
                except Exception as e:
                    st.warning(f"Summary generation failed; exporting captured posts without summary. Details: {e}")
            doc_bytes = create_docx(export_df, f"LinkedIn Saved Posts ({export_start} to {export_end})", summary)
            st.download_button(
                "⬇️ Download Word document",
                data=doc_bytes,
                file_name=f"linkedin_saved_posts_{export_start}_{export_end}.docx",
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                use_container_width=True,
            )
    else:
        st.write("Collect posts first to create a reading document.")

st.divider()
st.caption("Privacy & accuracy: this app uses your own LinkedIn session and Groq API key. LinkedIn's UI and terms may restrict automation; use only for your own account, at low volume, and stop if LinkedIn displays a verification or restriction. First-seen date is not the original save date. Post captions can be expanded where LinkedIn exposes a See more button; carousel/PDF slide contents are not guaranteed to be captured.")
