import json
import os
import random
import re
from collections import Counter
import matplotlib.pyplot as plt
from wordcloud import WordCloud

records = []
with open("outputs/logs/ratings.jsonl", "r", encoding="utf-8") as f:
    for line in f:
        if line.strip():
            records.append(json.loads(line))

NORMALIZE_MAP = {
    "difficuly communication": "difficult communication",
    "better communication": "better communication",
    "easy understanding": "easy understanding",
    "code-switching": "code-switching",
    "words misrepressentation: active and passive sentenses": "word misrepresentation",
    "less confusing for local farmers": "less confusing",
}

def extract_frequencies(subset):
    phrases = []
    for r in subset:
        raw = r.get("Reason", "").strip()
        for part in re.split(r"\s*&\s*", raw):
            cleaned = re.sub(r"\s+", " ", part.strip().lower())
            cleaned = NORMALIZE_MAP.get(cleaned, cleaned)
            if cleaned:
                phrases.append(cleaned.title())
    return Counter(phrases)

local_records = [r for r in records if r.get("Pref") in ("Yo", "Igb")]
eng_records = [r for r in records if r.get("Pref") == "Eng"]

# --- PICK ONE PALETTE OPTION BELOW ---

# Option A: Matches your Gradio App & Chart colors (Indigo / Leaf Green vs. Indigo / Terracotta)
LOCAL_COLORS = ["#1F2A5A", "#2F6B4F", "#3A4A8F", "#1E4D3B", "#2C3A74"]
ENG_COLORS   = ["#8B2635", "#B84A27", "#1F2A5A", "#A63A50", "#6E1D2A"]

# Option B: Clean Academic Teal vs. Coral/Plum (uncomment to use)
# LOCAL_COLORS = ["#0F4C5C", "#1B7A8C", "#2A9D8F", "#1D3557", "#264653"]
# ENG_COLORS   = ["#9E2A2B", "#C8553D", "#6D2E46", "#A44A3F", "#540B0E"]

# Option C: Minimalist Monochrome Navy vs. Slate/Burgundy (uncomment to use)
# LOCAL_COLORS = ["#102A43", "#243B53", "#334E68", "#486581"]
# ENG_COLORS   = ["#610316", "#8A041A", "#AB091E", "#4A5568"]

def make_color_func(palette, seed=42):
    rng = random.Random(seed)
    def color_func(word, font_size, position, orientation, random_state=None, **kwargs):
        return rng.choice(palette)
    return color_func

def build_wc(freq, palette):
    return WordCloud(
        width=1000,
        height=600,
        background_color="white",
        color_func=make_color_func(palette),
        prefer_horizontal=0.9,
        relative_scaling=0.5,
        min_font_size=14,
        random_state=42,
    ).generate_from_frequencies(freq)

wc_local = build_wc(extract_frequencies(local_records), LOCAL_COLORS)
wc_eng = build_wc(extract_frequencies(eng_records), ENG_COLORS)

downloads_dir = os.path.expanduser("~/Downloads")
os.makedirs(downloads_dir, exist_ok=True)

fig, axes = plt.subplots(1, 2, figsize=(16, 6), dpi=300)
axes[0].imshow(wc_local, interpolation="bilinear")
axes[0].axis("off")
axes[0].set_title(
    f"Reasons for Choosing Local Language (n = {len(local_records)})",
    fontsize=14,
    pad=12,
    fontweight="bold",
    color="#1F2A5A",
)

axes[1].imshow(wc_eng, interpolation="bilinear")
axes[1].axis("off")
axes[1].set_title(
    f"Reasons for Choosing English Over Local Language (n = {len(eng_records)})",
    fontsize=14,
    pad=12,
    fontweight="bold",
    color="#8B2635",
)

plt.tight_layout(pad=1.5)
combined_path = os.path.join(downloads_dir, "preference_wordclouds_split.png")
plt.savefig(combined_path, dpi=300, bbox_inches="tight")
wc_local.to_file(os.path.join(downloads_dir, "wordcloud_local_pref.png"))
wc_eng.to_file(os.path.join(downloads_dir, "wordcloud_english_pref.png"))
print("Saved to:", combined_path)