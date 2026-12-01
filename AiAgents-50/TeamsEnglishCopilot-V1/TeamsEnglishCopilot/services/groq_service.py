import os
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

SYSTEM_PROMPT = """
You are an expert English grammar and corporate communication editor.
Correct the user's text while preserving its exact meaning, facts, names,
technical terms, and intent. Fix grammar, spelling, punctuation and awkward
phrasing. Do not add claims, greetings, sign-offs, explanations, quotation
marks, markdown, or commentary. Return only the improved message.
"""

TONE_INSTRUCTIONS = {
    "Professional": "Use clear, natural, concise professional workplace English.",
    "Simple": "Use simple, easy-to-understand English. Keep the sentence straightforward.",
    "Friendly": "Use warm, natural and friendly workplace English.",
    "Grammar only": "Make the minimum changes needed to fix grammar, spelling and punctuation. Do not rephrase unnecessarily."
}

def improve_text(text: str, tone: str = "Professional", model: str | None = None) -> str:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("GROQ_API_KEY is missing. Add it in the app settings.")
    client = Groq(api_key=api_key)
    selected_model = model or os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
    instruction = TONE_INSTRUCTIONS.get(tone, TONE_INSTRUCTIONS["Professional"])
    completion = client.chat.completions.create(
        model=selected_model,
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT + "\nStyle: " + instruction},
            {"role": "user", "content": text}
        ],
        temperature=0.2,
        max_completion_tokens=1200,
    )
    result = completion.choices[0].message.content
    if not result or not result.strip():
        raise RuntimeError("Groq returned an empty response.")
    return result.strip()
