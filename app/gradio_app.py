"""Gradio chat app.   python -m app.gradio_app
"""

import asyncio
import json
import os
import time
import uuid

import gradio as gr

from agent.agent import AgentRuntime
from app.charts import build_figure, load_spec
from app.labels import EXAMPLES, t
from core import LOG_DIR
from pipelines import Translator, build_pipeline

APP_PIPELINE = os.getenv("APP_PIPELINE", "direct")    # "direct" or "translate"
MAX_TURNS = int(os.getenv("MAX_TURNS_PER_SESSION", "15"))   

_runtime: AgentRuntime | None = None
_translator: Translator | None = None
_init_lock = asyncio.Lock()


async def get_runtime():
    global _runtime, _translator
    async with _init_lock:
        if _runtime is None:
            _runtime = await AgentRuntime().__aenter__()
            _translator = Translator()
    return _runtime, _translator


def render(turns: list[dict], lang: str, view: str) -> list[gr.ChatMessage]:
    """Rebuild the whole chat from stored turns. `view` is 'local' or 'en'."""
    shown = lang if view == "local" else "English"
    msgs = []
    for turn in turns:
        msgs.append(gr.ChatMessage(role="user", content=turn["q"]))
        if turn.get("pending"):
            msgs.append(gr.ChatMessage(role="assistant", content=t(shown, "thinking")))
            continue
        text = turn["answer"] if view == "local" else (turn["answer_en"] or turn["answer"])
        msgs.append(gr.ChatMessage(role="assistant", content=text))
        if turn.get("chart"):
            msgs.append(gr.ChatMessage(role="assistant", content=gr.Plot(build_figure(turn["chart"], shown))))
    return msgs


def log(name: str, record: dict):
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    record = {"ts": time.strftime("%Y-%m-%d %H:%M:%S"), **record} 
    with (LOG_DIR / f"{name}.jsonl").open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def choose_language(lang: str):
    chips = EXAMPLES[lang]
    return (
        lang, uuid.uuid4().hex[:8], [], [],
        gr.update(visible=False), gr.update(visible=True),
        gr.update(choices=[(lang, "local"), ("English", "en")], value="local"),
        *[gr.update(value=c) for c in chips],
        gr.update(placeholder=t(lang, "placeholder")),
        f"{t(lang, 'source')} {t(lang, 'notice')}",
    )


async def respond(message, turns, lang, view, session_id):
    message = (message or "").strip()
    if not message:
        yield gr.update(), turns, gr.update()
        return
    if len(turns) >= MAX_TURNS:
        gr.Warning("Session limit reached. Please refresh to start again.")
        yield gr.update(), turns, gr.update()
        return

    yield render(turns + [{"q": message, "pending": True}], lang, view), turns, gr.update(value="", interactive=False)
    try:
        runtime, translator = await get_runtime()
        pipe = build_pipeline(APP_PIPELINE, runtime, lang, translator)
        result = await pipe.run_turn(session_id, message)
        result = await pipe.add_english_view(result)     
        spec = load_spec(result.chart_ids[-1]) if result.chart_ids else None
        turns = turns + [{"q": message, "answer": result.answer, "answer_en": result.answer_en, "chart": spec}]
        log("turns", {"session": session_id, "lang": lang, "pipeline": APP_PIPELINE,
                      "seconds": round(result.seconds, 2), "tokens": result.total_tokens,
                      "sql_valid": f"{result.sql_valid}/{result.sql_total}"})
    except Exception as exc:
        gr.Warning(f"Something went wrong: {type(exc).__name__}")
        turns = turns + [{"q": message, "answer": "⚠️ " + str(exc)[:200], "answer_en": None, "chart": None}]
    yield render(turns, lang, view), turns, gr.update(interactive=True)


def change_view(turns, lang, view):
    return render(turns, lang, view)


def save_rating(trust, clarity, turns, lang, view, session_id):
    if not turns or trust is None or clarity is None:
        gr.Warning("Answer a question and rate both items first.")
        return
    log("ratings", {"session": session_id, "lang": lang, "version_shown": "local" if view == "local" else "english",
                    "turn_index": len(turns) - 1, "trust": int(trust), "clarity": int(clarity)})
    gr.Info("Saved ✓")


def on_like(data: gr.LikeData, session_id):
    log("feedback", {"session": session_id, "message_index": data.index, "liked": data.liked})


CSS = """
:root { --indigo:#1F2A5A; --chalk:#F5F6F8; --maize:#E3A918; }
.gradio-container { max-width: 880px !important; margin: auto; font-size: 17px; }
#hero h1 { color: var(--indigo); font-size: 2rem; margin-bottom: .2rem; }
#hero p  { color: #4a5068; max-width: 52ch; }
.lang-btn { min-height: 120px; font-size: 1.7rem !important; font-weight: 700 !important;
            border: 3px solid var(--indigo) !important; background: white !important; color: var(--indigo) !important;
            border-radius: 14px !important; }
.lang-btn:hover, .lang-btn:focus-visible { background: var(--indigo) !important; color: white !important; }
.chip { font-size: .95rem !important; text-align: left !important; white-space: normal !important; }
#notice { color:#4a5068; font-size:.85rem; }
@media (max-width: 640px) { .gradio-container { font-size: 18px; } .lang-btn { min-height: 90px; } }
body, .gradio-container, .dark .gradio-container { background: #ffffff !important; color: #1a1f36 !important; }
.dark .message, .dark .bubble-wrap, .dark .bot { color: #1a1f36 !important; }
.user, .dark .user, [data-testid="user"] { background-color: #1F2A5A !important; border-color: #1F2A5A !important; }
.user, .user *, .dark .user, .dark .user *, [data-testid="user"], [data-testid="user"] * { color: #ffffff !important; }
"""

THEME = gr.themes.Base(
    primary_hue=gr.themes.Color(c50="#eef0f8", c100="#dde1f1", c200="#bcc4e2", c300="#8f9bcb", c400="#5f6fb0",
                                c500="#3a4a8f", c600="#2c3a74", c700="#1F2A5A", c800="#171f44", c900="#10162f", c950="#0a0e20"),
    neutral_hue="slate",
    font=[gr.themes.GoogleFont("Noto Sans"), "system-ui", "sans-serif"],   # full coverage of ẹ ọ ṣ ị ụ and tone marks
).set(
    body_background_fill="white",             body_background_fill_dark="white",
    background_fill_primary="white",          background_fill_primary_dark="white",
    background_fill_secondary="white",        background_fill_secondary_dark="white",
    block_background_fill="white",            block_background_fill_dark="white",
    input_background_fill="white",            input_background_fill_dark="white",
    body_text_color="#1a1f36",                body_text_color_dark="#1a1f36",
    block_label_text_color="#1a1f36",         block_label_text_color_dark="#1a1f36",
    block_border_color="#d9dce6",             block_border_color_dark="#d9dce6",
)

with gr.Blocks(title="Crop Price Assistant") as demo:
    lang_s, session_s = gr.State(None), gr.State("")
    turns_s = gr.State([])

    with gr.Column(visible=True, elem_id="hero") as landing:
        gr.Markdown("# Crop Price Assistant\nAsk about market prices in your language. Pick one to start.")
        with gr.Row():
            yo_btn = gr.Button("Yorùbá", elem_classes="lang-btn")
            ig_btn = gr.Button("Igbo", elem_classes="lang-btn")

    with gr.Column(visible=False) as chat_col:
        view_radio = gr.Radio(choices=[("Local", "local"), ("English", "en")], value="local", label="Show answers in")
        chatbot = gr.Chatbot(height=560, label="", layout="bubble", feedback_options=("Like", "Dislike"))
        with gr.Row():
            chips = [gr.Button("", elem_classes="chip", size="sm") for _ in range(3)]
        with gr.Row():
            box = gr.Textbox(show_label=False, scale=6, lines=1, max_lines=3, container=False)
            send = gr.Button("Send", variant="primary", scale=1)
        with gr.Accordion("Rate this answer (study)", open=False):
            trust = gr.Radio([1, 2, 3, 4, 5], label="I trust the information given by this answer. (1 = not at all, 5 = completely)")
            clarity = gr.Radio([1, 2, 3, 4, 5], label="The answer and chart were clear and easy to understand. (1 = not at all, 5 = very)")
            rate_btn = gr.Button("Save rating")
        notice = gr.Markdown(elem_id="notice")

    choose_outputs = [lang_s, session_s, turns_s, chatbot, landing, chat_col, view_radio, *chips, box, notice]
    yo_btn.click(lambda: choose_language("Yoruba"), None, choose_outputs)
    ig_btn.click(lambda: choose_language("Igbo"), None, choose_outputs)

    for chip in chips:
        chip.click(lambda text: text, chip, box)

    run_inputs = [box, turns_s, lang_s, view_radio, session_s]
    run_outputs = [chatbot, turns_s, box]
    box.submit(respond, run_inputs, run_outputs)
    send.click(respond, run_inputs, run_outputs)
    view_radio.change(change_view, [turns_s, lang_s, view_radio], chatbot)
    rate_btn.click(save_rating, [trust, clarity, turns_s, lang_s, view_radio, session_s], None)
    chatbot.like(on_like, [session_s], None)

if __name__ == "__main__":
    demo.queue(default_concurrency_limit=4).launch(theme=THEME, css=CSS)
