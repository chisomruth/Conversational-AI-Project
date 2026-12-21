"""Builds the LangChain agents on top of ONE persistent MCP connection."""

import sys
from contextlib import AsyncExitStack

from fastmcp.client.transports import StdioTransport
from langchain.agents import create_agent
from langchain.mcp import MCPAdapter
from langgraph.checkpoint.memory import InMemorySaver

from core import AGENT_MODEL, ROOT
from llm import llm
from prompts.agentsprompt import get_agent_prompt


class AgentRuntime:
    """async with AgentRuntime() as rt"""

    def __init__(self, model: str | None = None):
        self.model = model or AGENT_MODEL
        self.checkpointer = InMemorySaver() 
        self._stack = AsyncExitStack()
        self._agents: dict[tuple, object] = {}
        self.tools = []

    async def __aenter__(self):
        transport = StdioTransport(
            command=sys.executable, args=["-m", "tools.db_tools"], cwd=str(ROOT)
        )
        adapter = MCPAdapter(transport)
        await self._stack.enter_async_context(adapter)   # keeps the server alive
        self.tools = await adapter.list_tools()
        return self

    async def __aexit__(self, *exc):
        await self._stack.aclose()

    def agent(self, language: str, translate_first: bool):
        key = ("english",) if translate_first else ("direct", language)
        if key not in self._agents:
            self._agents[key] = create_agent(
                model=llm(self.model),
                tools=self.tools,
                system_prompt=get_agent_prompt(language, translate_first),
                checkpointer=self.checkpointer,
            )
        return self._agents[key]
