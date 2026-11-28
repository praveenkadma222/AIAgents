# LinkedIn Saved Posts AI Reader

A local Streamlit app for collecting your own LinkedIn saved-post cards, browsing them by date, asking questions with Groq, and exporting a Word reading document.

## Features

- Streamlit dashboard and post library
- Manual LinkedIn sign-in through a visible Chromium window
- Collect saved-post cards from your own logged-in session
- Display captured LinkedIn post images in the post library
- Date filters, author/text search, document/carousel filter
- Chat with saved posts using Groq
- Weekly / last-week / this-month / custom ISO date-range requests in chat
- Word document export containing captured post text, author, first-seen date and URL
- Optional Groq-generated digest at the beginning of the Word document

## Important limitations

1. LinkedIn does not expose the original date on which a post was saved in this page. The app records `first_seen`, meaning the date this app first captured it. Run collection regularly for useful weekly grouping.
2. LinkedIn's interface changes often. The collector is selector-based and may need maintenance.
3. Post captions can be expanded when LinkedIn exposes a "See more" button. Document/carousel slide text is not guaranteed to be captured from the embedded viewer. Download the original document separately and add its text/OCR if you need every slide.
4. Run **Collect saved posts now** once to add images to posts collected before image support. Images load from LinkedIn's media CDN, so they must remain accessible there.
5. Use only your own account, at low volume, and in a way permitted by LinkedIn's current terms. Do not bypass login, CAPTCHA, rate limits, or security checks. Stop if LinkedIn asks for verification.
6. The app sends selected captured post text to Groq when you chat or generate a summary. Do not send confidential or sensitive content unless you are comfortable with Groq's data handling terms.

## Setup (Windows PowerShell)

```powershell
cd linkedin_saved_posts_ai
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install --upgrade pip
pip install -r requirements.txt
playwright install chromium
```

Set your Groq key for this terminal session:

```powershell
$env:GROQ_API_KEY="your_groq_api_key"
$env:GROQ_MODEL="openai/gpt-oss-20b"
```

Get a key from https://console.groq.com/keys.

Run:

```powershell
streamlit run app.py
```

In the app:
1. Enter the Groq API key in the sidebar (or set the environment variable).
2. Click **Connect LinkedIn**. A browser opens; sign in manually and complete any verification.
3. Finish sign-in and any verification in the browser. The app detects the completed sign-in, saves the session, and collects saved posts automatically; they appear in the Post library.
4. To refresh the library later, click **Collect saved posts now**.
5. Use the Post library, Ask your posts, or Reading document tabs.

## Weekly collection with Windows Task Scheduler

After you have connected LinkedIn once, create a weekly task that runs the collector using the same Python environment and project folder.

Program/script:
`C:\path\to\linkedin_saved_posts_ai\.venv\Scripts\python.exe`

Add arguments:
`collect_weekly.py`

Start in:
`C:\path\to\linkedin_saved_posts_ai`

Schedule it weekly. Keep the Windows user session and browser session valid. If LinkedIn requires sign-in again, open the Streamlit app and reconnect manually.

## Data files

- `data/posts.json`: collected post text and metadata
- `data/linkedin_state.json`: private LinkedIn browser session; never commit or share this file

Add `data/` to `.gitignore` if using Git.
![alt text](image.png)
![alt text](image-1.png)