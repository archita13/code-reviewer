from __future__ import annotations

# multi_agent/base.py
# A reusable base for all agents in the system

import anthropic
from dotenv import load_dotenv
from dataclasses import dataclass, field
from typing import Any
from typing import AsyncIterator
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

load_dotenv()  # Load environment variables from .env file

# ── Shared async client — one instance for the whole process ──
# Creating a new client per call is wasteful (no connection reuse).
# A single AsyncAnthropic instance uses an internal httpx connection pool.
_client: anthropic.AsyncAnthropic | None = None

def get_client() -> anthropic.AsyncAnthropic:
    global _client
    if _client is None:
        _client = anthropic.AsyncAnthropic()
    return _client

@dataclass
class AgentMessage:
    """Typed Message passed between agents"""
    content: str    # the main text content
    agent: str = "" # which agent produced this message
    metadata: dict = field(default_factory=dict)  # structured data

class Agent:
    """
    Async base agent class. Subclass this for each specialist agent.
    Each agent has its own system prompt, model, and optional tools.

    Key design decisions:
    - All I/O is async — never blocks the event loop
    - Single shared client — connection pool reuse
    - Built-in retry for transient API errors
    - Cost tracking on every call
    - Context manager support for cleanup
    """
    name: str = "agent"
    model: str = "claude-haiku-4-5" # use cheaper model for workers
    system_prompt: str = "You are a assistant for reviewing code."
    tools: list = field(default_factory=list)
    max_tokens: int = 500
    temperature: float = 0.0

    def __init__(self):
        self.client = get_client()

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        # Client cleanup happens at process level, not per-agent
        pass


    @retry(
        retry=retry_if_exception_type(
            (anthropic.RateLimitError, anthropic.APIConnectionError)
        ),
        wait=wait_exponential(multiplier=1, min=2, max=60),
        stop=stop_after_attempt(4),
    )
    async def _call(
        self,
        messages: list[dict],
        tools: list[dict] | None = None,
        **kwargs,
    ) -> anthropic.types.Message:
        """Raw async API call with retry. Not for direct use."""
        params = dict(
            model=self.model,
            max_tokens=self.max_tokens,
            system=self.system_prompt,
            messages=messages,
            **kwargs,
        )
        if tools:
            params["tools"] = tools
        return await self.client.messages.create(**params)
    
    async def run(self, input_message:AgentMessage )-> AgentMessage:
        """
        Run this agent on a single input message. Returns complete response.
        Override this in subclasses that need tools or multi-turn.
        """
        response = await self._call(
            messages=[{"role": "user", "content": input_message.content}]
        )
        return AgentMessage(
            content = response.content[0].text,
            agent=self.name,
            metadata={
                 "model":         response.model,
                "input_tokens": response.usage.input_tokens,
                "output_tokens": response.usage.output_tokens,
            }
        )
    
    def __repr__(self):
        return f"{self.__class__.__name__}(name={self.name})"
    
async def run_worker_async(worker: Agent, task: str) -> AgentMessage:
    """Run a single worker asynchronously."""
    response = await get_client().messages.create(
        model=worker.model,
        max_tokens=500,
        system=worker.system_prompt,
        messages=[{"role": "user", "content": task}],
    )
    return AgentMessage(
        content=response.content[0].text,
        agent=worker.name,
        metadata={
            "input_tokens": response.usage.input_tokens,
            "output_tokens": response.usage.output_tokens,
        }
    )