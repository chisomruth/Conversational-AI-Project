"""Scoring. Every function takes the answer IN THE USER'S LANGUAGE and compares it with the
reference IN THE SAME LANGUAGE."""

import re
import unicodedata
import asyncio
import numpy as np
from pydantic import BaseModel, Field
from mlx_lm import generate, load

from core import JUDGE_MODEL
from llm import llm
from prompts.judgeprompt import JUDGE_SYSTEM, JUDGE_USER


import json
import re
from langchain_huggingface import ChatHuggingFace, HuggingFacePipeline


# 1. response accuracy
def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKD", text)
    return "".join(c for c in text if not unicodedata.combining(c)).lower()


def _numbers(text: str) -> list[float]:
    return [float(x.replace(",", "")) for x in re.findall(r"\d+(?:,\d{3})*(?:\.\d+)?", text)]


def answer_is_accurate(answer: str, key_values: list[str], rel_tol: float = 0.005) -> bool:
    """True if EVERY key value appears. Numbers match within 0.5%; text matches ignoring
    case and diacritics. Put only language-neutral values in key_values (prices, market
    names, years), not words like month names that change per language."""
    nums, flat = _numbers(answer), _norm(answer)
    for kv in (k.strip() for k in key_values if k.strip()):
        try:
            target = float(kv.replace(",", ""))
            if not any(abs(n - target) <= rel_tol * max(1.0, abs(target)) for n in nums):
                return False
        except ValueError:
            if _norm(kv) not in flat:
                return False
    return True


#  2. semantic similarity
class SemanticScorer:
    """LaBSE covers Yoruba and Igbo explicitly. Check any embedding model you swap in does too."""

    def __init__(self, backend: str = "labse"):
        if backend == "labse":
            from sentence_transformers import SentenceTransformer
            model = SentenceTransformer("sentence-transformers/LaBSE")
            self._embed = lambda texts: model.encode(texts, normalize_embeddings=True)
        elif backend == "openai":
            from langchain_openai import OpenAIEmbeddings
            from core import load_key
            emb = OpenAIEmbeddings(model="text-embedding-3-large", api_key=load_key())
            self._embed = lambda texts: np.array(emb.embed_documents(texts))
        else:
            raise ValueError(backend)

    def similarity(self, answer: str, reference: str) -> float:
        a, b = self._embed([answer, reference])
        return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))


# 3. LLM-as-a-judge
class JudgeScores(BaseModel):
    correctness: int = Field(ge=1, le=5)
    helpfulness: int = Field(ge=1, le=5)
    rationale: str



class LLMJudge:
    def __init__(self, model: str | None = None):
        self.model_name = model or JUDGE_MODEL
        self._model, self._tokenizer = load(self.model_name)

    def _score_sync(self, language: str, question: str, answer: str, reference: str, db_result: str) -> JudgeScores:
        sys_prompt = (
            JUDGE_SYSTEM.format(language=language)
            + '\nOutput ONLY a single JSON object: {"correctness": <1-5>, "helpfulness": <1-5>, "rationale": "<one short English sentence>"}.'
        )
        messages = [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": JUDGE_USER.format(
                question=question, answer=answer, reference=reference, db_result=db_result
            )},
        ]
        prompt = self._tokenizer.apply_chat_template(
            messages, tokenize=False, add_generation_prompt=True
        ) + '{"correctness": '
        raw = '{"correctness": ' + generate(
            self._model, self._tokenizer, prompt=prompt, max_tokens=600, verbose=False
        )
        match = re.search(r"\{.*?\}", raw, flags=re.DOTALL)
        if match:
            try:
                return JudgeScores(**json.loads(match.group(0)))
            except Exception:
                pass
        c = re.search(r'"correctness"\s*:\s*([1-5])', raw)
        h = re.search(r'"helpfulness"\s*:\s*([1-5])', raw)
        r = re.search(r'"rationale"\s*:\s*"([^"]*)', raw)
        return JudgeScores(
            correctness=int(c.group(1)) if c else 1,
            helpfulness=int(h.group(1)) if h else 1,
            rationale=(r.group(1).strip() if r else raw[:200].replace("\n", " ")),
        )

    async def score(self, language, question, answer, reference, db_result) -> JudgeScores:
        return await asyncio.to_thread(
            self._score_sync, language, question, answer, reference, db_result
        )

    
def _norm_cell(val) -> str:
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return ""
    try:
        return f"{round(float(val), 2):.2f}"
    except (ValueError, TypeError):
        return str(val).strip()


def sql_exec_match(repo, gt_sql: str, generated_sqls: list[str]) -> bool:
    """True if the agent's final SELECT query returns the same rows and covers all ground-truth column values."""
    if not generated_sqls:
        return False
    try:
        gt_df = repo.query(gt_sql)
        pred_df = repo.query(generated_sqls[-1])
        if len(gt_df) != len(pred_df):
            return False
        if gt_df.empty:
            return True
        gt_cols = [sorted(_norm_cell(v) for v in gt_df[c].tolist()) for c in gt_df.columns]
        pred_cols = [sorted(_norm_cell(v) for v in pred_df[c].tolist()) for c in pred_df.columns]
        return all(gc in pred_cols for gc in gt_cols)
    except Exception:
        return False