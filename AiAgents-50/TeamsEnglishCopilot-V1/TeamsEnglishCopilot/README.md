# Teams English AI Copilot

A Windows desktop assistant that improves selected text in Microsoft Teams (and most other Windows apps) using Groq.

## Features
- Global shortcut: `Ctrl + Shift + G`
- Grammar correction and professional workplace rephrasing
- Professional, Simple, Friendly and Grammar-only styles
- Manual testing window
- Groq model configurable in the UI

## Requirements
- Windows 10/11
- Python 3.10 or newer (64-bit recommended)
- Internet access for Groq API calls
- A Groq API key

## Installation

Open PowerShell in this folder:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If PowerShell blocks activation, run this once in the current terminal:
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

## Run

```powershell
python app.py
```

Paste your Groq API key into Groq settings and click **Save settings**. The app writes it to `.env` in this project folder. Keep `.env` private and do not commit it to source control.

## Use in Teams
1. Start Teams desktop and sign in.
2. Run `python app.py` and leave the Copilot window open.
3. In a Teams message box, type a sentence.
4. Select the sentence or paragraph with the mouse.
5. Press `Ctrl + Shift + G`.
6. Wait for the corrected text to replace the selection.
7. Review the result before pressing Enter or Send.

The shortcut works globally, not only in Teams.

## Important clipboard behaviour
The app temporarily uses the Windows clipboard to capture the selection and paste the corrected result. It restores the previous clipboard content after pasting. Do not press Ctrl+C/Ctrl+V while the correction is running.

Some protected or elevated applications may block global keyboard hooks. If the shortcut does not work, run the app with the same Windows privilege level as the target application. Avoid running as administrator unless required.

## Security and privacy
Selected text is sent to Groq's cloud API for processing. Do not use it for confidential, regulated, customer-sensitive or company-restricted information unless your organisation has approved this use. Store the API key only in the local `.env` file. Never share or commit it.

## Troubleshooting
- **API key error:** check the key in the app and save settings again.
- **Model error:** choose an active model available to your Groq account. The default is `openai/gpt-oss-20b`.
- **No text captured:** select text first, then press the shortcut.
- **Shortcut not detected:** check that another app is not using `Ctrl + Shift + G`; restart the app.
- **Teams paste issue:** click the Teams message composer, select text, then trigger the shortcut.

## Notes
This is a clipboard-based desktop integration, not a Microsoft Teams plugin. It does not send messages automatically. You remain in control and must review and send the corrected text yourself.
