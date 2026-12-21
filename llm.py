from langchain_openai import ChatOpenAI

from core import AGENT_MODEL, load_key


def llm(
    model: str | None = None,
    max_tokens: int = 1500,
    base_url: str | None = None,
    api_key: str | None = None,
) -> ChatOpenAI:
    return ChatOpenAI(
        model=model or AGENT_MODEL,
        reasoning_effort="none",
        temperature=0,
        max_tokens=max_tokens,
        timeout=60,
        max_retries=3,
        base_url=base_url,
        api_key=api_key or load_key(),
    )