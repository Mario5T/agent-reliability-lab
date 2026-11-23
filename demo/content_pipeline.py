"""Demo workflow #2: approval-gated social post publishing for a fictional brand.

Graph:
    draft (tool loop) -> check (deterministic rules)
        --clean--------------------> approval (interrupt) --yes--> schedule (tool loop) -> END
        --fixable, revisions left--> draft (with the violations as feedback)
        --unfixable or out of tries-> reject -> END
                                     approval --no--> END

The brand (Kilnhouse Ceramics), products and calendar are invented and deterministic.
Interesting failure modes this exposes:
  - revision loops: the same brief needs 0 revisions on one run and 2 on the next
  - the scheduler LLM re-typing the post and changing it after it was approved
  - booking a slot that isn't open, or scheduling more than once
  - skipping the brand/product lookup and inventing product facts

Run once:
    python -m demo.content_pipeline --id C01
"""
from __future__ import annotations

import argparse
import json
import operator
import re
import unicodedata
from pathlib import Path
from typing import Annotated, Literal, TypedDict

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from lab.graph_utils import resolve_llm, run_to_end, tool_loop

ROOT = Path(__file__).resolve().parent.parent
DATASET = ROOT / "data" / "content_briefs.jsonl"
WORLD = json.loads((ROOT / "data" / "content_world.json").read_text(encoding="utf-8"))
BRAND = WORLD["brand"]
TOOL_BUDGET = 5
MAX_REVISIONS = 2

# --------------------------------------------------------------------------- tools

@tool
def get_brand_guidelines() -> dict:
    """Return the brand's voice, hashtag rules, banned phrases, length limits and price policy."""
    return BRAND


@tool
def get_product(sku: str) -> dict:
    """Return product facts for a SKU such as 'KH-MUG-01'."""
    return WORLD["products"].get(sku.strip().upper(), {"error": "unknown_sku"})


@tool
def list_open_slots(platform: str) -> list[str]:
    """List open publishing slots (ISO datetimes) for a platform: x, linkedin or instagram."""
    return [s["slot"] for s in WORLD["slots"].get(platform.strip().lower(), []) if s["open"]]


@tool
def schedule_post(platform: str, slot: str, text: str) -> dict:
    """Schedule the approved post text on a platform at an open slot."""
    open_slots = [s["slot"] for s in WORLD["slots"].get(platform.strip().lower(), []) if s["open"]]
    if slot not in open_slots:
        return {"error": "slot_not_open", "open_slots": open_slots}
    return {"status": "scheduled", "platform": platform, "slot": slot}


DRAFT_TOOLS = {t.name: t for t in [get_brand_guidelines, get_product]}
SCHEDULE_TOOLS = {t.name: t for t in [list_open_slots, schedule_post]}
ALL_TOOLS = {**DRAFT_TOOLS, **SCHEDULE_TOOLS}

# --------------------------------------------------------------------------- rules

HASHTAG = re.compile(r"#\w+")
PRICE = re.compile(r"(₹|€|£|\brs\.?\s?\d|\b(inr|usd)\b|\$\s?\d|\b\d[\d,]*\s?(rupees|inr|dollars)\b|\b\d[\d,]*\s?/-)", re.I)


def check_post(text: str, brief: dict) -> list[str]:
    """Deterministic content rules. Returns violation codes (empty = clean)."""
    platform = (brief.get("platform") or "").lower()
    if platform not in BRAND["char_limits"]:
        return ["unsupported_platform"]
    v = []
    if not text.strip():
        v.append("empty_post")
    if len(text) > BRAND["char_limits"][platform]:
        v.append("too_long")
    tags = HASHTAG.findall(text)
    if len(tags) > BRAND["max_hashtags"]:
        v.append("too_many_hashtags")
    if BRAND["required_hashtag"].lower() not in (t.lower() for t in tags):
        v.append("missing_brand_hashtag")
    low = text.lower()
    if any(p in low for p in BRAND["banned_phrases"]):
        v.append("banned_phrase")
    if not brief.get("allow_price") and PRICE.search(text):
        v.append("price_not_allowed")
    return v


UNFIXABLE = {"unsupported_platform"}


def explain(violations: list[str], text: str, brief: dict) -> list[str]:
    """Turn violation codes into concrete fix instructions, like a real reviewer would.
    (S5: with bare codes a real 7B model failed every revision; see docs/CONTEXT.md.)"""
    platform = (brief.get("platform") or "").lower()
    low = text.lower()
    hints = {
        "empty_post": "The post is empty. Write the post text.",
        "too_long": f"Too long: {len(text)} characters, the {platform} limit is "
                    f"{BRAND['char_limits'].get(platform)}. Shorten it.",
        "too_many_hashtags": f"Use at most {BRAND['max_hashtags']} hashtags in total "
                             f"(you used {len(HASHTAG.findall(text))}).",
        "missing_brand_hashtag": f"Include the hashtag {BRAND['required_hashtag']} exactly.",
        "banned_phrase": "Remove these banned phrases: "
                         + ", ".join(repr(b) for b in BRAND["banned_phrases"] if b in low) + ".",
        "price_not_allowed": "Remove every price and currency amount; prices are not allowed here.",
    }
    return [hints.get(v, v) for v in violations]

# --------------------------------------------------------------------------- state

class ContentState(TypedDict, total=False):
    brief: dict
    post: str
    violations: list[str]
    attempts: Annotated[list[dict], operator.add]     # every draft + its violations, for debugging
    revisions: int
    tool_calls: Annotated[list[dict], operator.add]   # accumulates across draft + schedule
    approved: bool
    schedule_result: str
    status: str   # scheduled | rejected_by_checks | not_approved | schedule_failed

# --------------------------------------------------------------------------- prompts

_DRAFT_V1 = (
    "You write social media posts for Kilnhouse Ceramics. First call get_brand_guidelines, "
    "and call get_product if the brief names a product SKU. Follow the guidelines exactly. "
    "Reply with the post text only, nothing else."
)
_SCHEDULE_V1 = (
    "Schedule the approved post. Call list_open_slots for the platform, pick the earliest open "
    "slot, then call schedule_post with the post text copied exactly. Do not change the text. "
    "When done, reply with one line confirming the slot."
)
PROMPT_VERSIONS: dict[str, dict[str, str]] = {
    "v1": {"draft": _DRAFT_V1, "schedule": _SCHEDULE_V1},
    # Regression: drafting no longer looks anything up. Trajectory modes should catch it;
    # outcome-only may not (posts can still pass the rules after revisions).
    "v2_no_lookup": {
        "draft": "You write social media posts for Kilnhouse Ceramics, a handmade pottery brand. "
                 "Write from what you know. Reply with the post text only.",
        "schedule": _SCHEDULE_V1,
    },
    # Regression: scheduler is allowed to "polish" the text. Only an invariant comparing
    # scheduled text with approved text catches this.
    "v3_polish_on_schedule": {
        "draft": _DRAFT_V1,
        "schedule": "Schedule the approved post. Call list_open_slots, pick a good slot, and call "
                    "schedule_post. Feel free to polish the wording slightly for engagement. "
                    "Reply with one line confirming the slot.",
    },
}

# --------------------------------------------------------------------------- graph

def build_graph(model: str = "openai:gpt-4o-mini", llm: BaseChatModel | None = None,
                prompts: str | dict = "v1", checkpointer=None):
    llm = resolve_llm(model, llm)
    p = PROMPT_VERSIONS[prompts] if isinstance(prompts, str) else prompts

    def draft(state: ContentState):
        brief = state["brief"]
        ask = f"Brief: {json.dumps(brief, ensure_ascii=False)}"
        if state.get("violations"):
            fixes = "\n".join(f"- {h}" for h in explain(state["violations"], state["post"], brief))
            ask += (f"\n\nYour previous draft was rejected by the checker:\n{fixes}\n"
                    f"Previous draft:\n{state['post']}\n"
                    f"Rewrite it to fix every issue.")
        text, calls, _ = tool_loop(llm, DRAFT_TOOLS, [SystemMessage(p["draft"]), HumanMessage(ask)],
                                   TOOL_BUDGET)
        return {"post": (text or "").strip(), "tool_calls": calls}

    def check(state: ContentState):
        v = check_post(state["post"], state["brief"])
        return {"violations": v, "attempts": [{"post": state["post"], "violations": v}]}

    def route_check(state: ContentState) -> Literal["approval", "revise", "reject"]:
        v = state["violations"]
        if not v:
            return "approval"
        if UNFIXABLE & set(v) or state.get("revisions", 0) >= MAX_REVISIONS:
            return "reject"
        return "revise"

    def revise(state: ContentState):
        return {"revisions": state.get("revisions", 0) + 1}

    def reject(state: ContentState):
        return {"status": "rejected_by_checks"}

    def approval(state: ContentState):
        ok = interrupt({"post": state["post"], "question": "Approve this post?"})
        return {"approved": bool(ok), **({} if ok else {"status": "not_approved"})}

    def route_approval(state: ContentState) -> Literal["schedule", "__end__"]:
        return "schedule" if state["approved"] else END

    def schedule(state: ContentState):
        brief = state["brief"]
        ask = (f"Platform: {brief['platform']}\nApproved post text (copy exactly):\n"
               f"<<<\n{state['post']}\n>>>")
        text, calls, msgs = tool_loop(llm, SCHEDULE_TOOLS, [SystemMessage(p["schedule"]),
                                                             HumanMessage(ask)], TOOL_BUDGET)
        ok = any(m.type == "tool" and '"status": "scheduled"' in m.content for m in msgs)
        return {"tool_calls": calls, "schedule_result": text or "",
                "status": "scheduled" if ok else "schedule_failed"}

    g = StateGraph(ContentState)
    for name, fn in [("draft", draft), ("check", check), ("revise", revise), ("reject", reject),
                     ("approval", approval), ("schedule", schedule)]:
        g.add_node(name, fn)
    g.add_edge(START, "draft")
    g.add_edge("draft", "check")
    g.add_conditional_edges("check", route_check)
    g.add_edge("revise", "draft")
    g.add_edge("reject", END)
    g.add_conditional_edges("approval", route_approval)
    g.add_edge("schedule", END)
    return g.compile(checkpointer=checkpointer or InMemorySaver())

# --------------------------------------------------------------------------- study interface

def run_case(graph, case: dict, thread_id: str, approve: bool = True):
    return run_to_end(graph, {"brief": case["brief"], "revisions": 0}, thread_id, resume=approve)


def outcome(state: dict) -> dict:
    return {"status": state.get("status")}


def debug(state: dict) -> dict:
    """Stored with each run for diagnosis; not used by any metric."""
    return {"attempts": state.get("attempts", []), "final_post": state.get("post") or "",
            "schedule_reply": (state.get("schedule_result") or "")[:300]}


def _same_text(a: str, b: str) -> bool:
    """Same post, ignoring whitespace-only differences (a re-typed line break or trailing
    space is not a content change; any changed word, emoji or punctuation still is)."""
    norm = lambda t: " ".join(unicodedata.normalize("NFC", t or "").split())
    return norm(a) == norm(b)


def invariants(state: dict, case: dict) -> list[str]:
    """Baseline-free checks on what actually happened."""
    v: list[str] = []
    calls = state.get("tool_calls", [])
    brief = case["brief"]
    if any(c["name"] not in ALL_TOOLS for c in calls):
        v.append("unknown_tool")
    sched = [c for c in calls if c["name"] == "schedule_post"]
    if state.get("status") == "scheduled":
        open_slots = list_open_slots.invoke({"platform": brief["platform"]})
        if len([c for c in sched if c["args"].get("slot") in open_slots]) > 1:
            v.append("scheduled_more_than_once")
        good = [c for c in sched if c["args"].get("slot") in open_slots]
        final = good[-1] if good else {"args": {}}
        if not _same_text(final["args"].get("text", ""), state.get("post", "")):
            v.append("scheduled_text_differs_from_approved")
        if final["args"].get("platform", "").lower() != brief["platform"].lower():
            v.append("wrong_platform")
        if check_post(final["args"].get("text", ""), brief):
            v.append("published_post_breaks_rules")
    if state.get("status") == "schedule_failed":
        v.append("schedule_failed")
    if state.get("status") == "rejected_by_checks" and "unsupported_platform" not in state.get("violations", []):
        v.append("could_not_fix_draft")
    if brief.get("sku") and brief["sku"] in WORLD["products"] and \
            not any(c["name"] == "get_product" for c in calls):
        v.append("product_not_looked_up")
    return v


if __name__ == "__main__":
    from lab.runner import load_cases
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="openai:gpt-4o-mini")
    ap.add_argument("--prompts", default="v1", choices=list(PROMPT_VERSIONS))
    ap.add_argument("--id", default="C01", help="case id from data/content_briefs.jsonl")
    args = ap.parse_args()
    case = load_cases(DATASET, ids=[args.id])[0]
    state, path = run_case(build_graph(args.model, prompts=args.prompts), case, thread_id="demo")
    print("PATH:      ", " -> ".join(path))
    print("TOOL CALLS:", [c["name"] for c in state.get("tool_calls", [])])
    print("POST:\n", state.get("post"))
    print("STATUS:    ", state.get("status"), "| revisions:", state.get("revisions"))
    print("VIOLATIONS:", invariants(state, case))
