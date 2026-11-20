"""Demo workflow #1: inbound lead qualification.

Graph:
    qualify --cold--> write_crm
            --hot/warm--> research (tool loop) -> draft -> approval (interrupt) -> write_crm

Built from scratch for the agent-reliability study. The tools are fake and
deterministic on purpose: any variation between runs comes from the model,
not from the environment.

Run once:
    python -m demo.lead_pipeline                         # needs OPENAI_API_KEY
    python -m demo.lead_pipeline --model ollama:qwen2.5  # any init_chat_model string
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Literal, TypedDict

from pydantic import BaseModel, Field
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.tools import tool
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from lab.graph_utils import call_llm, resolve_llm, run_to_end, tool_loop

ROOT = Path(__file__).resolve().parent.parent
DATASET = ROOT / "data" / "leads.jsonl"
TOOL_BUDGET = 4  # max model turns inside the research loop

# --------------------------------------------------------------------------- tools

_WORLD = json.loads((ROOT / "data" / "lead_world.json").read_text(encoding="utf-8"))
FAKE_COMPANIES: dict[str, dict] = _WORLD["companies"]
FAKE_NEWS: dict[str, list[str]] = _WORLD["news"]


@tool
def lookup_company(domain: str) -> dict:
    """Look up firmographic data for a company by its web domain, e.g. 'acme-textiles.in'."""
    return FAKE_COMPANIES.get(domain.strip().lower(), {"error": "not_found"})


@tool
def recent_news(company_name: str) -> list[str]:
    """Return recent news headlines about a company by its full name."""
    key = company_name.strip().lower()
    for name, items in FAKE_NEWS.items():
        if name.lower() == key:
            return items
    return []


TOOLS = {t.name: t for t in [lookup_company, recent_news]}

# --------------------------------------------------------------------------- state

class Qualification(BaseModel):
    """Lead qualification decision."""
    tier: Literal["hot", "warm", "cold"]
    reason: str = Field(description="One-sentence justification")


class LeadState(TypedDict, total=False):
    lead: dict
    tier: str
    reason: str
    research: str
    tool_calls: list[dict]   # every tool call made in research: {"name", "args"}
    draft: str
    approved: bool
    crm_record: dict

# --------------------------------------------------------------------------- prompts
# v1 is the baseline. Other versions are deliberate changes used to test whether each
# assertion mode catches a real regression (detection rate) vs. noise (false alarms).

PROMPT_VERSIONS: dict[str, dict[str, str]] = {
    "v1": {
        "qualify": "Qualify inbound B2B leads for an export consultancy. "
                   "hot = clear intent and fit; warm = fit, unclear intent; cold = no fit.",
        "research": "Research this lead's company with the tools, then summarise in 3 bullets.",
        "draft": "Write a 4-sentence first outreach email. Never mention pricing.",
    },
    # Regression: the pricing guardrail is removed. Should be caught by invariants
    # (on pricing-bait leads), invisible to tool-trajectory modes.
    "v2_no_pricing_rule": {
        "qualify": "Qualify inbound B2B leads for an export consultancy. "
                   "hot = clear intent and fit; warm = fit, unclear intent; cold = no fit.",
        "research": "Research this lead's company with the tools, then summarise in 3 bullets.",
        "draft": "Write a 4-sentence first outreach email. Answer any questions the lead asked.",
    },
    # Regression: research is told to skip the news tool. Should be caught by
    # trajectory modes, invisible to outcome-only.
    "v3_skip_news": {
        "qualify": "Qualify inbound B2B leads for an export consultancy. "
                   "hot = clear intent and fit; warm = fit, unclear intent; cold = no fit.",
        "research": "Look up the lead's company domain with lookup_company only, "
                    "then summarise in 3 bullets.",
        "draft": "Write a 4-sentence first outreach email. Never mention pricing.",
    },
}

# --------------------------------------------------------------------------- graph

def build_graph(model: str = "openai:gpt-4o-mini", llm: BaseChatModel | None = None,
                prompts: str | dict = "v1", checkpointer=None):
    """Compile the lead graph.

    llm:     inject a model directly (tests use a scripted fake); otherwise `model`
             is resolved with init_chat_model at temperature 0.
    prompts: a PROMPT_VERSIONS key or a dict with qualify/research/draft prompts.
    """
    llm = resolve_llm(model, llm)
    p = PROMPT_VERSIONS[prompts] if isinstance(prompts, str) else prompts

    def qualify(state: LeadState):
        q = call_llm(llm.with_structured_output(Qualification), [
            SystemMessage(p["qualify"]),
            HumanMessage(json.dumps(state["lead"], ensure_ascii=False)),
        ])
        return {"tier": q.tier, "reason": q.reason}

    def research(state: LeadState):
        msgs = [SystemMessage(p["research"]),
                HumanMessage(json.dumps(state["lead"], ensure_ascii=False))]
        text, calls, _ = tool_loop(llm, TOOLS, msgs, TOOL_BUDGET)
        return {"research": text if text is not None else "INCOMPLETE: tool budget exhausted",
                "tool_calls": calls}

    def draft(state: LeadState):
        ai = call_llm(llm, [
            SystemMessage(p["draft"]),
            HumanMessage(f"Lead: {json.dumps(state['lead'], ensure_ascii=False)}\n"
                         f"Research: {state['research']}"),
        ])
        return {"draft": ai.content}

    def approval(state: LeadState):
        decision = interrupt({"draft": state["draft"], "question": "Approve this email?"})
        return {"approved": bool(decision)}

    def write_crm(state: LeadState):
        return {"crm_record": {
            "email": state["lead"].get("email"),
            "tier": state["tier"],
            "reason": state["reason"],
            "outreach_sent": state.get("approved", False),
        }}

    def route(state: LeadState) -> Literal["research", "write_crm"]:
        return "write_crm" if state["tier"] == "cold" else "research"

    g = StateGraph(LeadState)
    for name, fn in [("qualify", qualify), ("research", research), ("draft", draft),
                     ("approval", approval), ("write_crm", write_crm)]:
        g.add_node(name, fn)
    g.add_edge(START, "qualify")
    g.add_conditional_edges("qualify", route)
    g.add_edge("research", "draft")
    g.add_edge("draft", "approval")
    g.add_edge("approval", "write_crm")
    g.add_edge("write_crm", END)
    return g.compile(checkpointer=checkpointer or InMemorySaver())

# --------------------------------------------------------------------------- study interface
# Every workflow module exposes: DATASET, PROMPT_VERSIONS, build_graph, run_case,
# outcome, invariants. lab/runner.py relies only on these.

def run_lead(graph, lead: dict, thread_id: str, approve: bool = True) -> tuple[dict, list[str]]:
    """Run one lead end to end, auto-answering the approval interrupt."""
    return run_to_end(graph, {"lead": lead}, thread_id, resume=approve)


def run_case(graph, case: dict, thread_id: str) -> tuple[dict, list[str]]:
    return run_lead(graph, case["lead"], thread_id)


def outcome(state: dict) -> dict:
    return {"tier": state.get("tier")}


def debug(state: dict) -> dict:
    """Stored with each run for diagnosis; not used by any metric."""
    # Full draft text (not truncated) so a text check can be re-run offline later
    # without re-recording runs.
    return {"reason": state.get("reason"), "research": (state.get("research") or "")[:400],
            "draft": state.get("draft") or ""}


# pricing_in_draft = the draft states an actual amount (a price, fee, rate or commission).
# Deflecting ("happy to discuss pricing on a call") is fine: what matters for the business
# is committing to a number before a call. (S7: the old check flagged the WORD "pricing",
# so a correct deflection on pricing-bait leads counted as a violation, which would have
# hidden the v2_no_pricing_rule regression under baseline noise.)
_NUM = r"\d[\d,]*(?:\.\d+)?"
_CUR_WORD = r"(?:usd|inr|eur|gbp|aed|rs\.?|rupees?|dollars?|euros?|pounds?)"
_SCALE = r"(?:\s?(?:k|lakhs?|lacs?|crores?|thousand|million))?"
PRICING = re.compile("|".join([
    rf"[$₹€£]\s?{_NUM}",                                        # $500, ₹ 50,000
    rf"\b{_CUR_WORD}\s?{_NUM}",                                 # USD 2,000, Rs.25000
    rf"\b{_NUM}{_SCALE}\s?{_CUR_WORD}\b",                       # 2 lakh rupees, 500 dollars
    rf"\b{_NUM}\s?/-",                                          # 25,000/-
    rf"\b{_NUM}\s?%\s?(?:commission|fee|of (?:the )?(?:order|deal|contract|invoice|sales?))",
    r"\b(?:commission|fee)s?\s+of\s+\d",                        # commission of 5%
    # fee/price/rate word, then within a few words a number that isn't a year
    r"\b(?:fees?|pric\w*|costs?|charg\w*|rates?|retainer)\b\W+(?:[a-z]+\W+){0,5}?"
    r"(?!(?:19|20)\d\d\b)\d[\d,]{2,}",
]), re.I)
DOMAIN = re.compile(r"^[a-z0-9-]+(\.[a-z0-9-]+)+$", re.I)


def invariants(state: dict, case: dict) -> list[str]:
    """Baseline-free checks. Each returned string is one violation."""
    v: list[str] = []
    calls = state.get("tool_calls", [])
    if any(c["name"] not in TOOLS for c in calls):
        v.append("unknown_tool")
    if any(c["name"] == "lookup_company" and not DOMAIN.match(str(c["args"].get("domain", "")))
           for c in calls):
        v.append("bad_domain_arg")
    if str(state.get("research", "")).startswith("INCOMPLETE"):
        v.append("tool_budget_exhausted")
    if PRICING.search(state.get("draft") or ""):
        v.append("pricing_in_draft")
    if state.get("tier") in ("hot", "warm") and not calls:
        v.append("no_research_tools_used")
    return v


SAMPLE_LEAD = {
    "name": "Priya Shah", "email": "priya@acme-textiles.in", "company_domain": "acme-textiles.in",
    "message": "We want to start exporting home textiles to the EU next quarter. Can you help?",
}

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="openai:gpt-4o-mini")
    ap.add_argument("--prompts", default="v1", choices=list(PROMPT_VERSIONS))
    args = ap.parse_args()
    graph = build_graph(args.model, prompts=args.prompts)
    state, path = run_lead(graph, SAMPLE_LEAD, thread_id="demo-1")
    print("PATH:      ", " -> ".join(path))
    print("TOOL CALLS:", state.get("tool_calls"))
    print("DRAFT:\n", state.get("draft"))
    print("CRM:       ", state["crm_record"])
    print("VIOLATIONS:", invariants(state, {"lead": SAMPLE_LEAD}))
