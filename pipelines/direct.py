"""Pipeline A: the agent reads the Yoruba/Igbo question and answers in that language."""

import time

from pipelines.base import Pipeline, TurnResult, read_tool_activity, usage_of


class DirectPipeline(Pipeline):
    name = "direct"

    async def run_turn(self, session_id: str, question: str) -> TurnResult:
        t0 = time.perf_counter()
        agent = self.runtime.agent(self.language, translate_first=False)
        new, answer, secs = await self._run_agent(agent, f"A-{session_id}", question)
        act = read_tool_activity(new)
        return TurnResult(
            pipeline=self.name, language=self.language, question=question, answer=answer,
            sql_queries=act["sql"], sql_total=act["sql_total"], sql_valid=act["sql_valid"],
            tool_names=act["tools"], chart_ids=act["charts"],
            steps=[usage_of(new, "agent", self.runtime.model, secs)],
            seconds=time.perf_counter() - t0,
        )
