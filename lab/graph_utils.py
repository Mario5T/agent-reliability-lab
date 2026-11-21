"""Helpers shared by all demo workflows."""
from __future__ import annotations

import json
import random
import time
from typing import Any

from lab.errors import RETRYABLE, classify

from langchain_core.messages import AIMessage, BaseMessage, ToolMessage
from langgraph.types import Command


# Retry policy for single model calls. Free tiers throw 429s mid-run; retrying the CALL
# (not the whole run) keeps the run going and wastes no tokens. The runner may adjust this.
RETRY_POLICY: dict[str, Any] = {"max_attempts": 6, "base_delay": 5.0, "max_delay": 90.0,
                                "sleep": time.sleep, "on_retry": None}


def call_llm(runnable, msgs):
    """invoke() with backoff on rate limits / 5xx / network errors. Other errors
    (bad key, quota used up, agent bugs) propagate immediately."""
    p = RETRY_POLICY
    for attempt in range(p["max_attempts"]):
        try:
            return runnable.invoke(msgs)
        except Exception as e:
            if classify(e) not in RETRYABLE or attempt == p["max_attempts"] - 1:
                raise
            delay = min(p["max_delay"], p["base_delay"] * 2 ** attempt) * (0.8 + 0.4 * random.random())
            if p["on_retry"]:
                p["on_retry"](classify(e), attempt + 1, delay)
            p["sleep"](delay)


def tool_loop(llm, tools: dict, msgs: list[BaseMessage], budget: int):
    """Let the model call tools until it answers in text or the budget runs out.

    Returns (final_text or None if budget exhausted, calls, msgs).
    Unknown tool names are recorded and answered with an error, never raised,
    because a hallucinated tool is one of the failure modes being measured.
    """
    agent = llm.bind_tools(list(tools.values()))
    calls: list[dict] = []
    for _ in range(budget):
        ai = call_llm(agent, msgs)
        msgs.append(ai)
        if not ai.tool_calls:
            break
        for tc in ai.tool_calls:
            calls.append({"name": tc["name"], "args": tc["args"]})
            fn = tools.get(tc["name"])
            try:
                out = fn.invoke(tc["args"]) if fn else {"error": f"unknown_tool:{tc['name']}"}
            except Exception as e:  # bad args (missing field, wrong type) -> tool error, keep going
                out = {"error": f"tool_error:{type(e).__name__}: {e}"}
            msgs.append(ToolMessage(content=json.dumps(out, ensure_ascii=False),
                                    tool_call_id=tc["id"]))
    last = msgs[-1]
    done = isinstance(last, AIMessage) and not last.tool_calls
    return (last.content if done else None), calls, msgs


def run_to_end(graph, payload: Any, thread_id: str, resume: Any = True,
               max_interrupts: int = 5) -> tuple[dict, list[str]]:
    """Stream a graph to completion, answering every interrupt with `resume`.

    Returns (final_state_values, node_path).
    """
    cfg = {"configurable": {"thread_id": thread_id}}
    path: list[str] = []
    for _ in range(max_interrupts + 1):
        interrupted = False
        for chunk in graph.stream(payload, cfg, stream_mode="updates"):
            for node in chunk:
                if node == "__interrupt__":
                    interrupted = True
                else:
                    path.append(node)
        if not interrupted:
            return graph.get_state(cfg).values, path
        payload = Command(resume=resume)
    raise RuntimeError(f"more than {max_interrupts} interrupts in one run")


def resolve_llm(model: str, llm=None):
    """Injected model if given (tests, runner), else build one from the model string."""
    if llm is not None:
        return llm
    from lab.providers import make_model
    return make_model(model)
