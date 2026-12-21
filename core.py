import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).resolve().parent
DATA_CSV = ROOT / "dataset" / "resource.csv"
CHART_DIR = ROOT / "outputs" / "charts"
RESULTS_DIR = ROOT / "outputs" / "results"
LOG_DIR = ROOT / "outputs" / "logs"

LANGUAGES = ("Yoruba", "Igbo")

AGENT_MODEL = "gpt-6-luna"
TRANSLATOR_MODEL = AGENT_MODEL

JUDGE_MODEL = os.getenv("JUDGE_MODEL") #mlx-community/Qwen2.5-7B-Instruct-4bit
JUDGE_BASE_URL = os.getenv("JUDGE_BASE_URL", "https://router.huggingface.co/v1")


def load_key() -> str:
    """Return the OpenAI API key from the environment (.env is loaded above)."""
    key = os.getenv("OPENAI_API_KEY")
    if not key:
        raise ValueError("OPENAI_API_KEY not found. Put it in .env or the host's secrets.")
    return key


def load_hf_key() -> str:
    """Return the Hugging Face token from the environment."""
    key = os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACEHUB_API_TOKEN")
    if not key:
        raise ValueError("HF_TOKEN not found. Put your Hugging Face token in .env.")
    return key