"""Mini NotebookLM - cyber-styled, source-grounded Gen AI study assistant.

Streamlit + Gemini. Features:
1. YouTube Summarizer  (long videos / podcasts too, can be added as a source)
2. Chat with Sources   (strictly grounded: answers only from your sources, with verified quotes)
3. Quiz & Flashcards   (generated only from your sources)
4. Mind Map            (generated only from your sources)
"""

import html
import io
import json
import os
import re
import time
import urllib.parse
import urllib.request

import streamlit as st
from google import genai
from google.genai import types
from pypdf import PdfReader

st.set_page_config(page_title="Mini NotebookLM", page_icon="🛰️", layout="wide")

MAX_SOURCE_CHARS = 1_500_000  # ~375k tokens, fits Gemini Flash context
CHUNK_CHARS = 60_000  # size of each part when summarizing very long videos

# ----------------------------------------------------------------------------
# Cyber theme
# ----------------------------------------------------------------------------
CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@500;700;900&family=Rajdhani:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap');
:root{--cyan:#00f5ff;--mag:#ff2bd6;--vio:#8a5cff;--panel:rgba(12,18,38,.72);--line:rgba(0,245,255,.28);}
.stApp{
  background:
    radial-gradient(1100px 600px at 8% -10%, rgba(138,92,255,.25), transparent 60%),
    radial-gradient(900px 500px at 100% 0%, rgba(0,245,255,.16), transparent 55%),
    linear-gradient(rgba(0,245,255,.045) 1px, transparent 1px),
    linear-gradient(90deg, rgba(0,245,255,.045) 1px, transparent 1px),
    #05060d;
  background-size:auto,auto,42px 42px,42px 42px,auto;
  background-attachment:fixed;
  color:#e6faff;
}
.stApp, .stMarkdown, .stMarkdown p, label, input, textarea{font-family:'Rajdhani',sans-serif !important; font-size:1.3rem;}
h1,h2,h3,h4{font-family:'Orbitron',sans-serif !important; letter-spacing:1px; color:#e6faff;}
header[data-testid="stHeader"]{background:transparent;}
section[data-testid="stSidebar"]{background:linear-gradient(180deg,#070a18,#0b1030);border-right:1px solid var(--line);}
.hero{padding:26px 28px;margin-bottom:18px;border:1px solid var(--line);border-radius:18px;
  background:linear-gradient(135deg,rgba(0,245,255,.08),rgba(255,43,214,.07));
  box-shadow:0 0 30px rgba(0,245,255,.12), inset 0 0 40px rgba(138,92,255,.08);}
.hero h1{font-size:3.8rem;margin:6px 0 4px 0;font-weight:900;
  background:linear-gradient(90deg,#00f5ff,#8a5cff,#ff2bd6);-webkit-background-clip:text;background-clip:text;color:transparent;
  text-shadow:0 0 28px rgba(0,245,255,.35);}
.hero p{margin:0;color:#9fdcff;font-size:1.5rem;}
.badge{display:inline-block;font-family:'JetBrains Mono',monospace;font-size:.78rem;color:#00f5ff;
  border:1px solid var(--line);border-radius:999px;padding:3px 12px;margin-right:8px;background:rgba(0,245,255,.07);}
.badge.lock{color:#ff2bd6;border-color:rgba(255,43,214,.4);background:rgba(255,43,214,.07);}
.stats{display:flex;gap:12px;margin:6px 0 18px 0;flex-wrap:wrap;}
.stat{flex:1;min-width:140px;padding:12px 16px;border:1px solid var(--line);border-radius:14px;background:var(--panel);}
.stat b{display:block;font-family:'Orbitron',sans-serif;font-size:2.1rem;color:#00f5ff;text-shadow:0 0 12px rgba(0,245,255,.5);}
.stat span{color:#8fb7c9;font-size:1.05rem;text-transform:uppercase;letter-spacing:1px;}
.chip{display:block;margin:6px 0;padding:7px 10px;border:1px solid var(--line);border-radius:10px;
  background:rgba(0,245,255,.06);font-size:.95rem;word-break:break-word;}
.evidence{margin:8px 0;padding:10px 14px;border-left:3px solid var(--mag);border-radius:8px;
  background:rgba(255,43,214,.06);font-family:'JetBrains Mono',monospace;font-size:.85rem;color:#ffd9f7;}
.evidence small{display:block;color:#ff7be5;margin-bottom:4px;font-family:'Rajdhani',sans-serif;font-size:.9rem;letter-spacing:.5px;}
.boundary{padding:14px 18px;border:1px dashed rgba(255,43,214,.6);border-radius:12px;background:rgba(255,43,214,.07);color:#ffd9f7;}
.flashcard{min-height:190px;display:flex;align-items:center;justify-content:center;text-align:center;padding:28px;
  border-radius:18px;border:1px solid var(--cyan);font-size:1.35rem;
  background:linear-gradient(135deg,rgba(0,245,255,.10),rgba(138,92,255,.14));
  box-shadow:0 0 28px rgba(0,245,255,.22);}
.flashcard.back{border-color:var(--mag);background:linear-gradient(135deg,rgba(255,43,214,.12),rgba(138,92,255,.14));box-shadow:0 0 28px rgba(255,43,214,.25);}
.stTabs [data-baseweb="tab-list"]{gap:8px;border-bottom:1px solid var(--line);}
.stTabs [data-baseweb="tab"]{background:rgba(0,245,255,.05);border:1px solid var(--line);border-bottom:none;
  border-radius:12px 12px 0 0;padding:10px 18px;color:#9fdcff;}
.stTabs [aria-selected="true"]{background:linear-gradient(180deg,rgba(0,245,255,.2),rgba(255,43,214,.08));color:#fff;}
.stTabs [data-baseweb="tab-highlight"]{background:var(--cyan);box-shadow:0 0 12px var(--cyan);}
.stButton>button{background:linear-gradient(135deg,rgba(0,245,255,.14),rgba(138,92,255,.2));border:1px solid var(--cyan);
  color:#e6faff;border-radius:12px;font-weight:600;letter-spacing:.5px;transition:all .2s;}
.stButton>button:hover{box-shadow:0 0 18px rgba(0,245,255,.6);transform:translateY(-1px);border-color:var(--mag);color:#fff;}
.stButton>button[kind="primary"]{background:linear-gradient(135deg,#00f5ff,#8a5cff);color:#04060f;border:none;font-weight:700;}
.stTextInput input,.stTextArea textarea,.stSelectbox [data-baseweb="select"]>div{background:rgba(6,10,26,.85) !important;
  border:1px solid var(--line) !important;border-radius:10px !important;color:#e6faff !important;}
.stTextInput input:focus,.stTextArea textarea:focus{border-color:var(--cyan) !important;box-shadow:0 0 12px rgba(0,245,255,.4) !important;}
[data-testid="stChatMessage"]{background:var(--panel);border:1px solid var(--line);border-left:3px solid var(--cyan);border-radius:14px;}
[data-testid="stChatInput"]{border:1px solid var(--cyan);border-radius:14px;box-shadow:0 0 16px rgba(0,245,255,.2);}
[data-testid="stVerticalBlockBorderWrapper"]{border-color:var(--line) !important;border-radius:14px !important;background:rgba(8,12,28,.55);}
[data-testid="stFileUploader"] section{background:rgba(0,245,255,.05);border:1px dashed var(--cyan);border-radius:12px;}
[data-testid="stExpander"]{border:1px solid var(--line);border-radius:12px;background:rgba(8,12,28,.5);}
.block-container{max-width:100% !important;padding:1.2rem 3rem 3rem 3rem !important;}
label p{font-size:1.2rem !important;}
.stButton>button{font-size:1.15rem;padding:.6rem 1rem;}
.tile{text-align:center;padding:26px 14px 20px 14px;margin-bottom:8px;border:1px solid var(--line);border-radius:20px;
  background:var(--panel);transition:all .2s;}
.tile .ico{font-size:4rem;line-height:1.1;}
.tile .nm{font-family:'Orbitron',sans-serif;font-size:1.6rem;font-weight:700;margin-top:8px;color:#e6faff;}
.tile .ds{color:#8fb7c9;font-size:1.1rem;margin-top:4px;}
.tile.active{border-color:var(--cyan);background:linear-gradient(135deg,rgba(0,245,255,.16),rgba(255,43,214,.10));
  box-shadow:0 0 30px rgba(0,245,255,.4);}
.tile.active .nm{color:#00f5ff;text-shadow:0 0 14px rgba(0,245,255,.7);}
::-webkit-scrollbar{width:8px;height:8px}::-webkit-scrollbar-thumb{background:linear-gradient(var(--cyan),var(--mag));border-radius:8px}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

# ----------------------------------------------------------------------------
# Prompts
# ----------------------------------------------------------------------------
GROUNDED_SYSTEM = """You are a strictly source-grounded research assistant (like NotebookLM).
Rules:
1. Use ONLY the text inside <sources>. NEVER use outside knowledge, even if you know the answer.
2. If the sources do not contain the answer, set "found" to false and leave "answer" empty.
3. Every claim must be backed by a short VERBATIM quote (max 40 words) copied exactly,
   character for character, from the sources. Do not include [Page n] or [mm:ss] markers inside a quote.
4. Never guess, speculate or fill gaps.
Return ONLY JSON in this form:
{"found": true or false, "answer": "...", "citations": [{"source": "source name", "quote": "exact quote", "location": "page number or timestamp if visible, else empty"}]}"""

STYLE_PROMPTS = {
    "Short summary": "Write a short summary (5-7 sentences).",
    "Detailed summary": "Write a detailed, well-structured summary with headings.",
    "Bullet points": "Summarize as clear bullet points grouped by topic.",
    "Key takeaways + timeline": "Give the 7-10 key takeaways, then a timeline of important moments with timestamps.",
    "Chapters with timestamps (best for podcasts)": (
        "Split this into chapters. For each chapter give: timestamp, a title and a 2-3 sentence summary. "
        "Finish with the top 5 insights and any people, books or tools mentioned."
    ),
}


# ----------------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------------
def get_api_key() -> str:
    """Read the key from Streamlit Secrets (or an environment variable). No input box."""
    for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
        try:
            if st.secrets[name]:
                return st.secrets[name]
        except Exception:
            pass
        if os.environ.get(name):
            return os.environ[name]
    return ""


PREFERRED_MODELS = [
    "gemini-3.5-flash",
    "gemini-3.5-flash-lite",
    "gemini-3-flash",
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-2.0-flash",
]
SKIP_WORDS = ("tts", "image", "embedding", "live", "audio", "robotics", "computer", "imagen", "veo")


def available_models(client):
    """Ask the API which models this key can use (cached per session)."""
    if "avail" not in st.session_state:
        names = []
        try:
            for m in client.models.list():
                if "generateContent" in (getattr(m, "supported_actions", None) or []):
                    names.append(m.name.replace("models/", ""))
        except Exception:
            pass
        st.session_state.avail = names
    return st.session_state.avail


def model_order(client, choice):
    """Models to try, best first. 'Auto' = best available; otherwise the chosen model first."""
    avail = available_models(client)
    ordered = [m for m in PREFERRED_MODELS if m in avail] if avail else list(PREFERRED_MODELS)
    extras = sorted(
        (m for m in avail
         if m.startswith("gemini-") and ("flash" in m or "pro" in m)
         and m not in ordered and not any(w in m for w in SKIP_WORDS)),
        reverse=True,
    )
    order = ordered + extras
    if choice and choice != "Auto":
        order = [choice] + [m for m in order if m != choice]
    last_ok = st.session_state.get("last_ok")
    if last_ok in order and (not choice or choice == "Auto"):
        order = [last_ok] + [m for m in order if m != last_ok]
    return order or list(PREFERRED_MODELS)


def generate(client, model, contents, system=None, json_mode=False, temperature=0.3, low_res=False) -> str:
    """Try models one by one: if one is retired, over quota or overloaded, use the next."""
    config = types.GenerateContentConfig(
        system_instruction=system,
        temperature=temperature,
        response_mime_type="application/json" if json_mode else None,
        media_resolution=types.MediaResolution.MEDIA_RESOLUTION_LOW if low_res else None,
    )
    order = model_order(client, model)
    last_error = None
    for round_ in range(2):
        busy = False
        for name in order:
            try:
                response = client.models.generate_content(model=name, contents=contents, config=config)
                st.session_state.last_ok = name
                return response.text or ""
            except Exception as e:
                last_error = e
                msg = str(e)
                if any(c in msg for c in ("429", "RESOURCE_EXHAUSTED", "503", "UNAVAILABLE")):
                    busy = True
        if busy and round_ == 0:
            time.sleep(30)  # everything was busy / rate limited: wait once and retry
            continue
        break
    raise last_error


def parse_json(text: str):
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    return json.loads(text)


def esc(s) -> str:
    return html.escape(str(s))


@st.cache_data(show_spinner=False)
def parse_file(name: str, data: bytes) -> str:
    if name.lower().endswith(".pdf"):
        reader = PdfReader(io.BytesIO(data))
        pages = []
        for i, page in enumerate(reader.pages, 1):
            pages.append(f"[Page {i}]\n{page.extract_text() or ''}")
        return "\n".join(pages)
    return data.decode("utf-8", errors="ignore")


def build_sources(files, pasted_text, videos):
    """Return (combined source text wrapped per source, list of (icon, name, chars))."""
    blocks, names = [], []
    for f in files or []:
        text = parse_file(f.name, f.getvalue())
        blocks.append(f'<source name="{f.name}">\n{text}\n</source>')
        names.append(("📄", f.name, len(text)))
    if pasted_text.strip():
        blocks.append(f'<source name="Pasted text">\n{pasted_text}\n</source>')
        names.append(("📝", "Pasted text", len(pasted_text)))
    for title, text in videos.items():
        blocks.append(f'<source name="YouTube: {title}">\n{text}\n</source>')
        names.append(("▶️", f"YouTube: {title}", len(text)))
    return "\n\n".join(blocks)[:MAX_SOURCE_CHARS], names


def norm(s: str) -> str:
    s = re.sub(r"\[(?:page \d+|\d{1,2}:\d{2}(?::\d{2})?)\]", " ", s, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", s).strip().lower()


def verify_citations(citations, sources: str):
    """Keep only citations whose quote really appears in the sources."""
    haystack = norm(sources)
    good = []
    for c in citations or []:
        quote = norm(str(c.get("quote", "")))
        if len(quote) > 8 and quote in haystack:
            good.append(c)
    return good


def fmt_time(seconds: float) -> str:
    s = int(seconds)
    h, r = divmod(s, 3600)
    m, sec = divmod(r, 60)
    return f"{h}:{m:02d}:{sec:02d}" if h else f"{m:02d}:{sec:02d}"


def extract_video_id(url: str):
    match = re.search(r"(?:v=|youtu\.be/|shorts/|embed/|live/)([A-Za-z0-9_-]{11})", url or "")
    return match.group(1) if match else None


def get_title(video_id: str) -> str:
    try:
        target = urllib.parse.quote(f"https://www.youtube.com/watch?v={video_id}", safe="")
        with urllib.request.urlopen(f"https://www.youtube.com/oembed?url={target}&format=json", timeout=8) as r:
            return json.loads(r.read().decode())["title"]
    except Exception:
        return f"video {video_id}"


def get_transcript(video_id: str):
    """Fetch captions and return (timestamped text, duration in seconds)."""
    from youtube_transcript_api import YouTubeTranscriptApi

    api = YouTubeTranscriptApi()
    try:
        fetched = api.fetch(video_id, languages=["en", "en-US", "en-GB", "ur", "hi"])
    except Exception:
        fetched = next(iter(api.list(video_id))).fetch()

    lines, buf, start, last = [], [], 0.0, 0.0
    for snip in fetched:
        if not buf:
            start = snip.start
        buf.append(snip.text.replace("\n", " "))
        last = snip.start + getattr(snip, "duration", 0)
        if snip.start - start >= 30:
            lines.append(f"[{fmt_time(start)}] {' '.join(buf)}")
            buf = []
    if buf:
        lines.append(f"[{fmt_time(start)}] {' '.join(buf)}")
    return "\n".join(lines), last


def notes_from_video(client, model, url: str) -> str:
    """Fallback when captions are unavailable: Gemini watches/listens to the video."""
    prompt = (
        "Write detailed, faithful, timestamped notes ([mm:ss] at the start of each paragraph) covering the "
        "ENTIRE video or podcast from start to end, including who says what. Do not add outside information."
    )
    contents = types.Content(
        parts=[types.Part(file_data=types.FileData(file_uri=url)), types.Part(text=prompt)]
    )
    return generate(client, model, contents, low_res=True, temperature=0.2)


def chunk_lines(text: str, size: int):
    chunks, cur, n = [], [], 0
    for line in text.split("\n"):
        if n + len(line) > size and cur:
            chunks.append("\n".join(cur))
            cur, n = [], 0
        cur.append(line)
        n += len(line) + 1
    if cur:
        chunks.append("\n".join(cur))
    return chunks


def summarize_long(client, model, text: str, style: str, lang_rule: str) -> str:
    """Single call for normal videos, map-reduce for very long ones (podcasts)."""
    final_prompt = f"{STYLE_PROMPTS[style]} {lang_rule} Use only the content below."
    chunks = chunk_lines(text, CHUNK_CHARS)
    if len(chunks) == 1:
        return generate(client, model, f"{final_prompt}\n\nCONTENT:\n{text}")

    notes = []
    bar = st.progress(0.0, text="Starting long-form analysis...")
    for i, chunk in enumerate(chunks, 1):
        notes.append(
            generate(
                client,
                model,
                "These are part of a very long recording. Write detailed, faithful notes for this part. "
                "Keep the [timestamps] of important moments and the speakers' key points.\n\n" + chunk,
            )
        )
        bar.progress(i / len(chunks), text=f"Analysed part {i} of {len(chunks)}")
    bar.empty()
    return generate(client, model, f"{final_prompt}\n\nNOTES FROM ALL PARTS:\n" + "\n\n".join(notes))


def grounded_answer(client, model, question, history, sources, language):
    prompt = (
        f"<sources>\n{sources}\n</sources>\n\n"
        f"Previous conversation (context only, NOT a source):\n{history or '(none)'}\n\n"
        f"Question: {question}"
    )
    system = GROUNDED_SYSTEM + f"\nWrite the \"answer\" in {language}; keep quotes in their original language."
    try:
        data = parse_json(generate(client, model, prompt, system=system, json_mode=True, temperature=0.0))
    except Exception:
        return {"found": False, "answer": "", "citations": []}
    good = verify_citations(data.get("citations"), sources)
    if not data.get("found") or not good or not str(data.get("answer", "")).strip():
        return {"found": False, "answer": "", "citations": []}
    return {"found": True, "answer": data["answer"], "citations": good}


def render_message(m):
    if m["role"] == "user":
        st.markdown(m["content"])
        return
    if not m.get("found"):
        st.markdown(
            "<div class='boundary'>🔒 <b>Outside the source boundary.</b> I couldn't find this in your sources, "
            "so I won't guess. Add more sources or rephrase the question.</div>",
            unsafe_allow_html=True,
        )
        return
    st.markdown(m["content"])
    with st.expander(f"🔎 Evidence from your sources ({len(m['citations'])})"):
        for c in m["citations"]:
            where = f" · {esc(c.get('location'))}" if c.get("location") else ""
            st.markdown(
                f"<div class='evidence'><small>{esc(c.get('source', 'source'))}{where}</small>"
                f"“{esc(c.get('quote', ''))}”</div>",
                unsafe_allow_html=True,
            )


# ----------------------------------------------------------------------------
# Sidebar
# ----------------------------------------------------------------------------
st.sidebar.markdown("## 🛰️ CONTROL PANEL")
api_key = get_api_key()
model = st.sidebar.selectbox("🧠 Model", ["Auto"] + PREFERRED_MODELS, help="Auto picks the best model that works for your key.")
language = st.sidebar.selectbox("🌐 Output language", ["English", "Urdu", "Roman Urdu"])
st.sidebar.divider()
st.sidebar.markdown("### 📚 Your sources")
uploaded = st.sidebar.file_uploader("Upload PDF / TXT", type=["pdf", "txt", "md"], accept_multiple_files=True)
pasted = st.sidebar.text_area("…or paste text", height=130)

if "videos" not in st.session_state:
    st.session_state.videos = {}

sources, source_names = build_sources(uploaded, pasted, st.session_state.videos)
for icon, name, chars in source_names:
    st.sidebar.markdown(f"<span class='chip'>{icon} {esc(name)}<br><small>{chars:,} chars</small></span>", unsafe_allow_html=True)
if st.session_state.videos and st.sidebar.button("🗑️ Remove video sources"):
    st.session_state.videos = {}
    st.rerun()

# ----------------------------------------------------------------------------
# Header
# ----------------------------------------------------------------------------
st.markdown(
    """
<div class="hero">
<span class="badge">● SYSTEM ONLINE</span><span class="badge lock">🔒 GROUNDED MODE</span>
<h1>MINI NOTEBOOKLM</h1>
<p>Your sources. Your boundary. An AI that never wanders off.</p>
</div>
""",
    unsafe_allow_html=True,
)

if not api_key:
    st.error("API key not found. In Streamlit go to Settings → Secrets and add: GEMINI_API_KEY = \"your-key\"")
    st.stop()

client = genai.Client(api_key=api_key)
lang_rule = f"Write the output in {language}."

st.markdown(
    f"""
<div class="stats">
<div class="stat"><b>{len(source_names)}</b><span>Sources loaded</span></div>
<div class="stat"><b>{len(sources):,}</b><span>Characters</span></div>
<div class="stat"><b>{len(st.session_state.videos)}</b><span>Videos / podcasts</span></div>
<div class="stat"><b>ON</b><span>Boundary lock</span></div>
</div>
""",
    unsafe_allow_html=True,
)

PAGES = [
    ("yt", "▶️", "YouTube", "Summarize videos and podcasts"),
    ("chat", "💬", "Chat", "Ask your sources, no guessing"),
    ("quiz", "🧠", "Quiz & Cards", "Practice from your sources"),
    ("map", "🕸️", "Mind Map", "See the big picture"),
]
if "page" not in st.session_state:
    st.session_state.page = "yt"

for col, (key, icon, name, desc) in zip(st.columns(4, gap="large"), PAGES):
    active = st.session_state.page == key
    with col:
        st.markdown(
            f"<div class='tile {'active' if active else ''}'><div class='ico'>{icon}</div>"
            f"<div class='nm'>{name}</div><div class='ds'>{desc}</div></div>",
            unsafe_allow_html=True,
        )
        if st.button("● Selected" if active else f"Open {name}", key=f"nav_{key}",
                     use_container_width=True, type="primary" if active else "secondary"):
            st.session_state.page = key
            st.rerun()

page = st.session_state.page
st.divider()

# ----------------------------------------------------------------------------
# 1) YouTube summarizer (long videos & podcasts)
# ----------------------------------------------------------------------------
if page == "yt":
    st.subheader("YouTube & Podcast Summarizer")
    st.caption("Works with long videos and multi-hour podcasts. The video can also become a source for chat, quiz and mind map.")
    url = st.text_input("YouTube link", placeholder="https://www.youtube.com/watch?v=...")
    style = st.selectbox("Summary style", list(STYLE_PROMPTS.keys()))
    add_source = st.checkbox("Also add this video as a source (for Chat, Quiz, Mind Map)", value=True)

    if st.button("🚀 Analyse video", type="primary"):
        video_id = extract_video_id(url)
        if not video_id:
            st.error("Please paste a valid YouTube link.")
        else:
            try:
                with st.spinner("Fetching the video content..."):
                    title = get_title(video_id)
                    try:
                        text, duration = get_transcript(video_id)
                        method = "Captions"
                    except Exception:
                        text, duration = notes_from_video(client, model, url), 0
                        method = "Gemini watched the video"
                if not text.strip():
                    raise ValueError("No content could be read from this video.")
                summary = summarize_long(client, model, text, style, lang_rule)
                st.session_state.video_result = {
                    "title": title,
                    "summary": summary,
                    "words": len(text.split()),
                    "duration": fmt_time(duration) if duration else "n/a",
                    "method": method,
                }
                if add_source:
                    st.session_state.videos[title] = text
                    st.rerun()
            except Exception as e:
                st.error(f"Could not process this video (is it public?): {e}")

    result = st.session_state.get("video_result")
    if result:
        st.markdown(
            f"""
<div class="stats">
<div class="stat"><b>{esc(result['duration'])}</b><span>Duration</span></div>
<div class="stat"><b>{result['words']:,}</b><span>Words read</span></div>
<div class="stat"><b style="font-size:1rem">{esc(result['method'])}</b><span>Method</span></div>
</div>
""",
            unsafe_allow_html=True,
        )
        with st.container(border=True):
            st.markdown(f"#### {result['title']}")
            st.markdown(result["summary"])

# ----------------------------------------------------------------------------
# 2) Chat with sources (strictly grounded)
# ----------------------------------------------------------------------------
if page == "chat":
    st.subheader("Chat with your sources")
    st.caption("🔒 Answers come ONLY from your sources and every answer shows verified quotes. Nothing outside the boundary.")
    if "messages" not in st.session_state:
        st.session_state.messages = []

    if not sources:
        st.warning("Add a PDF, text or a YouTube video first.")
    else:
        for m in st.session_state.messages:
            with st.chat_message(m["role"]):
                render_message(m)

        question = st.chat_input("Ask something from your sources...")
        if question:
            st.session_state.messages.append({"role": "user", "content": question})
            with st.chat_message("user"):
                st.markdown(question)
            history = "\n".join(
                f"{m['role']}: {m['content']}" for m in st.session_state.messages[-7:-1] if m.get("content")
            )
            with st.chat_message("assistant"):
                with st.spinner("Scanning your sources..."):
                    res = grounded_answer(client, model, question, history, sources, language)
                msg = {"role": "assistant", "content": res["answer"], "found": res["found"], "citations": res["citations"]}
                render_message(msg)
            st.session_state.messages.append(msg)

        if st.session_state.messages and st.button("🧹 Clear chat"):
            st.session_state.messages = []
            st.rerun()

# ----------------------------------------------------------------------------
# 3) Quiz & flashcards
# ----------------------------------------------------------------------------
def card_nav(step):
    total = len(st.session_state.get("cards") or [1])
    st.session_state.card_i = (st.session_state.get("card_i", 0) + step) % total
    st.session_state.flip = False


def card_flip():
    st.session_state.flip = not st.session_state.get("flip", False)


if page == "quiz":
    st.subheader("Practice from your sources")
    if not sources:
        st.warning("Add a source first.")
    else:
        mode = st.radio("Create", ["Quiz (MCQ)", "Flashcards"], horizontal=True)
        count = st.slider("How many?", 3, 15, 5)
        if st.button("⚡ Generate", type="primary", key="gen_practice"):
            with st.spinner("Building from your sources..."):
                try:
                    if mode == "Quiz (MCQ)":
                        prompt = (
                            f"Create {count} multiple choice questions using ONLY the sources. "
                            'Return ONLY JSON: a list of objects with keys "question", "options" '
                            '(list of 4 strings), "answer_index" (0-3), "explanation". '
                            f"{lang_rule}\n\nSOURCES:\n{sources}"
                        )
                        st.session_state.quiz = parse_json(generate(client, model, prompt, json_mode=True))
                        st.session_state.cards = None
                    else:
                        prompt = (
                            f"Create {count} flashcards using ONLY the sources. Return ONLY JSON: "
                            'a list of objects with keys "front" and "back". '
                            f"{lang_rule}\n\nSOURCES:\n{sources}"
                        )
                        st.session_state.cards = parse_json(generate(client, model, prompt, json_mode=True))
                        st.session_state.quiz = None
                        st.session_state.card_i, st.session_state.flip = 0, False
                except Exception as e:
                    st.error(f"Could not generate: {e}")

        if st.session_state.get("quiz"):
            answers = {}
            for i, q in enumerate(st.session_state.quiz):
                with st.container(border=True):
                    answers[i] = st.radio(f"**{i + 1}. {q['question']}**", q["options"], index=None, key=f"q{i}")
            if st.button("✅ Check answers"):
                score = 0
                for i, q in enumerate(st.session_state.quiz):
                    correct = q["options"][q["answer_index"]]
                    if answers[i] == correct:
                        score += 1
                        st.success(f"Q{i + 1}: Correct")
                    else:
                        st.error(f"Q{i + 1}: Correct answer is **{correct}**. {q['explanation']}")
                st.metric("Score", f"{score} / {len(st.session_state.quiz)}")

        if st.session_state.get("cards"):
            cards = st.session_state.cards
            i = st.session_state.get("card_i", 0) % len(cards)
            flipped = st.session_state.get("flip", False)
            side = "back" if flipped else ""
            text = cards[i]["back"] if flipped else cards[i]["front"]
            st.markdown(f"<div class='flashcard {side}'>{esc(text)}</div>", unsafe_allow_html=True)
            st.caption(f"Card {i + 1} of {len(cards)} · {'answer' if flipped else 'question'}")
            c1, c2, c3 = st.columns(3)
            c1.button("⬅️ Previous", on_click=card_nav, args=(-1,), use_container_width=True)
            c2.button("🔄 Flip", on_click=card_flip, use_container_width=True)
            c3.button("Next ➡️", on_click=card_nav, args=(1,), use_container_width=True)

# ----------------------------------------------------------------------------
# 4) Mind map
# ----------------------------------------------------------------------------
if page == "map":
    st.subheader("Mind map of your sources")
    if not sources:
        st.warning("Add a source first.")
    else:
        if st.button("🕸️ Generate mind map", type="primary"):
            prompt = (
                "Create a mind map of the main topics using ONLY the sources, as Graphviz DOT code. "
                "Use a digraph with short node labels, one central node, max 25 nodes. "
                "Do not set any colors or styles. Return ONLY the DOT code.\n\n"
                f"SOURCES:\n{sources}"
            )
            with st.spinner("Drawing the network..."):
                dot = generate(client, model, prompt, temperature=0.2)
                dot = re.sub(r"^```(?:dot|graphviz)?|```$", "", dot.strip(), flags=re.MULTILINE).strip()
                theme = (
                    'bgcolor="transparent"; rankdir=LR; '
                    'node [shape=box, style="rounded,filled", fillcolor="#0b1230", color="#00f5ff", '
                    'fontcolor="#e6faff", fontname="Helvetica"]; edge [color="#ff2bd6"]; '
                )
                st.session_state.dot = dot.replace("{", "{ " + theme, 1) if "{" in dot else dot

        if st.session_state.get("dot"):
            try:
                st.graphviz_chart(st.session_state.dot, use_container_width=True)
            except Exception as e:
                st.error(f"Could not draw the graph: {e}")
            with st.expander("Show DOT code"):
                st.code(st.session_state.dot)

if st.session_state.get("last_ok"):
    st.sidebar.caption(f"⚙️ Last model used: {st.session_state.last_ok}")
