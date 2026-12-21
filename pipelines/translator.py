"""Separate translation calls (pipeline B, and the English view in the app)."""

import time

from langchain_core.messages import HumanMessage, SystemMessage

from core import TRANSLATOR_MODEL
from llm import llm
from pipelines.base import StepUsage, content_text
from prompts.translprompt import ANSWER_FROM_ENGLISH, ANSWER_TO_ENGLISH, QUESTION_TO_ENGLISH


class Translator:
    def __init__(self, model: str | None = None):
        self.model_name = model or TRANSLATOR_MODEL
        self._llm = llm(self.model_name)

    async def _call(self, system: str, text: str, step_name: str) -> tuple[str, StepUsage]:
        t0 = time.perf_counter()
        resp = await self._llm.ainvoke([SystemMessage(system), HumanMessage(text)])
        meta = resp.usage_metadata or {}
        step = StepUsage(
            name=step_name, model=self.model_name,
            input_tokens=meta.get("input_tokens", 0), output_tokens=meta.get("output_tokens", 0),
            seconds=time.perf_counter() - t0,
        )
        return content_text(resp.content).strip(), step

    async def question_to_english(self, text: str, language: str):
        return await self._call(QUESTION_TO_ENGLISH.format(language=language), text, "translate_in")

    async def answer_from_english(self, text: str, language: str):
        return await self._call(ANSWER_FROM_ENGLISH.format(language=language), text, "translate_out")

    async def answer_to_english(self, text: str, language: str):
        return await self._call(ANSWER_TO_ENGLISH.format(language=language), text, "translate_en_view")
