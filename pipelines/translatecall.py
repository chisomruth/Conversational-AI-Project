"""Pipeline B: translate question -> English agent -> translate answer back.
Three explicit steps, each timed and token-counted separately."""

import time

from pipelines.base import Pipeline, TurnResult, read_tool_activity, usage_of


class TranslateThenCallPipeline(Pipeline):
    name = "translate"

    async def run_turn(self, session_id: str, question: str) -> TurnResult:
        t0 = time.perf_counter()

        # 1. Yoruba/Igbo question -> English
        q_en, s_in = await self.translator.question_to_english(question, self.language)

        # 2. English agent calls the MCP tools (its memory is the English conversation)
        agent = self.runtime.agent(self.language, translate_first=True)
        new, answer_en, secs = await self._run_agent(agent, f"B-{session_id}", q_en)
        act = read_tool_activity(new)

        # 3. English answer -> Yoruba/Igbo (so the user, and the scorers, get the same language as in A)
        answer_local, s_out = await self.translator.answer_from_english(answer_en, self.language)

        return TurnResult(
            pipeline=self.name, language=self.language, question=question,
            answer=answer_local, answer_en=answer_en, translated_question=q_en,
            sql_queries=act["sql"], sql_total=act["sql_total"], sql_valid=act["sql_valid"],
            tool_names=act["tools"], chart_ids=act["charts"],
            steps=[s_in, usage_of(new, "agent", self.runtime.model, secs), s_out],
            seconds=time.perf_counter() - t0,
        )
