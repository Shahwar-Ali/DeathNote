# 🛰️ Mini NotebookLM

A cyber-styled Gen AI study assistant inspired by Google's NotebookLM, built with **Streamlit** and the **Gemini API**.

## Features

| # | Feature | What it does |
|---|---------|--------------|
| 1 | ▶️ **YouTube & Podcast Summarizer** | Paste a link and get a summary (short, detailed, bullets, timeline or chapters). Handles long videos and multi-hour podcasts by analysing them in parts. The video can be added as a source. |
| 2 | 💬 **Chat with Sources** | Ask questions about your PDFs, text or videos. **Strictly grounded**: answers come only from your sources, every answer shows verified quotes, and anything outside the sources is refused. |
| 3 | 🧠 **Quiz & Flashcards** | Generate MCQ quizzes (with score) or flip-style flashcards from your sources. |
| 4 | 🕸️ **Mind Map** | Turn your sources into a visual mind map. |

Output language: English, Urdu or Roman Urdu.

## How the "source boundary" works

- The model is told to use only the provided sources.
- It must return exact quotes as evidence.
- The app checks every quote against the real source text. If a quote is not found, the answer is rejected and the app shows *"Outside the source boundary"*.

## Run locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

Get a free API key from [Google AI Studio](https://aistudio.google.com/apikey) and set it as the `GEMINI_API_KEY` environment variable (or in `.streamlit/secrets.toml`) before running.

## Deploy on Streamlit Community Cloud

1. Push `app.py`, `requirements.txt`, `README.md` and `.streamlit/config.toml` to GitHub.
2. Go to [share.streamlit.io](https://share.streamlit.io) → **Create app** → choose your repo and `app.py`.
3. In **Advanced settings → Secrets** add:
   ```toml
   GEMINI_API_KEY = "your-key-here"
   ```
4. Deploy.

> ⚠️ Never commit your API key to GitHub.

## Notes

- Very long podcasts are processed in parts, so they take a few minutes (the free API tier has rate limits and the app waits and retries automatically).
- If a video has no captions, Gemini listens to the video instead.

## Tech stack

Python, Streamlit, Google Gemini API (`google-genai`), pypdf, youtube-transcript-api, Graphviz (via Streamlit).
