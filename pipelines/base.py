"""What every pipeline returns, and how telemetry is read from the message history.

Telemetry (tokens, tool calls, SQL validity) is taken from the finished message list instead
of middleware: MCP tools are async-only."""

from __future__ import annotations

import re
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage


def content_text(content) -> str:
    """Message content can be a string or a list of blocks (MCP tool results are lists)."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(
            b if isinstance(b, str) else b.get("text", "")
            for b in content if isinstance(b, (str, dict)) and (isinstance(b, str) or b.get("type") == "text")
        ).strip()
    return str(content)


@dataclass
class StepUsage:
    name: str               
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    seconds: float = 0.0

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens



@dataclass
class TurnResult:
    pipeline: str
    language: str
    question: str
    answer: str                               # in the user's language (what the user sees)
    answer_en: str | None = None            
    translated_question: str | None = None   
    sql_queries: list[str] = field(default_factory=list)
    sql_total: int = 0                        # query_csv calls
    sql_valid: int = 0                     
    tool_names: list[str] = field(default_factory=list)
    chart_ids: list[str] = field(default_factory=list)      # counted in the experiment
    steps: list[StepUsage] = field(default_factory=list)       # counted in the experiment
    extra_steps: list[StepUsage] = field(default_factory=list)
    seconds: float = 0.0

    input_tokens = property(lambda s: sum(x.input_tokens for x in s.steps))
    output_tokens = property(lambda s: sum(x.output_tokens for x in s.steps))
    total_tokens = property(lambda s: sum(x.total_tokens for x in s.steps))
    cost_usd = property(lambda s: 0.0)


def usage_of(messages, name: str, model: str, seconds: float) -> StepUsage:
    step = StepUsage(name=name, model=model, seconds=seconds)
    for m in messages:
        meta = getattr(m, "usage_metadata", None) if isinstance(m, AIMessage) else None
        if meta:
            step.input_tokens += meta.get("input_tokens", 0)
            step.output_tokens += meta.get("output_tokens", 0)
    return step


def read_tool_activity(new_messages) -> dict:
    """SQL queries, validity, tool names and chart ids from this turn's messages."""
    sql, valid, names, charts = [], 0, [], []
    pending: dict[str, dict] = {}
    for m in new_messages:
        if isinstance(m, AIMessage):
            for call in m.tool_calls:
                names.append(call["name"])
                pending[call["id"]] = call
        elif isinstance(m, ToolMessage):
            call = pending.get(m.tool_call_id, {})
            out = content_text(m.content)
            if call.get("name") == "query_csv":
                sql.append(call.get("args", {}).get("sql_query", ""))
                valid += out.startswith("OK")
            if m.name == "plot_time_series" or call.get("name") == "plot_time_series":
                charts += re.findall(r"chart_id=([0-9a-f]+)", out)
    return {"sql": sql, "sql_total": len(sql), "sql_valid": valid, "tools": names, "charts": charts}


class Pipeline(ABC):
    name: str

    def __init__(self, runtime, language: str, translator):
        self.runtime, self.language, self.translator = runtime, language, translator

    @abstractmethod
    async def run_turn(self, session_id: str, question: str) -> TurnResult: ...

    async def _run_agent(self, agent, thread_id: str, text: str):
        t0 = time.perf_counter()
        out = await agent.ainvoke(
            {"messages": [{"role": "user", "content": text}]},
            config={"configurable": {"thread_id": thread_id}, "recursion_limit": 20},
        )
        seconds = time.perf_counter() - t0
        msgs = out["messages"]
        last_user = max(i for i, m in enumerate(msgs) if isinstance(m, HumanMessage))
        new = msgs[last_user:]                      # only this turn
        return new, content_text(new[-1].content), seconds

    async def add_english_view(self, result: TurnResult) -> TurnResult:
        """For the app / design study: make sure an English version exists. Cost goes to
        `extra_steps`"""
        if result.answer_en is None:
            result.answer_en, step = await self.translator.answer_to_english(result.answer, self.language)
            result.extra_steps.append(step)
        return result
