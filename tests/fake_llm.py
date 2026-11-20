"""A scripted chat model for offline tests: returns queued AIMessages in order.

Supports bind_tools and with_structured_output (via the default tool-calling
path in BaseChatModel), so the real graph code runs unchanged with no API key.
"""
from __future__ import annotations

from typing import Any

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from pydantic import PrivateAttr


class ScriptedChatModel(BaseChatModel):
    responses: list[AIMessage]
    _i: int = PrivateAttr(default=0)

    @property
    def _llm_type(self) -> str:
        return "scripted"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs: Any) -> ChatResult:
        if self._i >= len(self.responses):
            raise RuntimeError(f"ScriptedChatModel ran out of responses after {self._i} calls")
        msg = self.responses[self._i]
        self._i += 1
        return ChatResult(generations=[ChatGeneration(message=msg)])

    def bind_tools(self, tools, **kwargs: Any):
        # Tools don't change what a scripted model says; return self so call counts stay shared.
        return self


def qualify_msg(tier: str, reason: str = "test") -> AIMessage:
    return AIMessage(content="", tool_calls=[{
        "name": "Qualification", "args": {"tier": tier, "reason": reason}, "id": "q1",
    }])


def tool_msg(name: str, args: dict, call_id: str) -> AIMessage:
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": call_id}])
