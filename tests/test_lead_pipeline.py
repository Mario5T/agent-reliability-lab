"""Offline tests for demo workflow #1. No API key needed: python -m pytest -q"""
from langchain_core.messages import AIMessage

from demo.lead_pipeline import SAMPLE_LEAD, TOOL_BUDGET, build_graph, run_lead
from tests.fake_llm import ScriptedChatModel, qualify_msg, tool_msg


def test_hot_lead_full_path():
    llm = ScriptedChatModel(responses=[
        qualify_msg("hot"),
        tool_msg("lookup_company", {"domain": "acme-textiles.in"}, "t1"),
        tool_msg("recent_news", {"company_name": "Acme Textiles"}, "t2"),
        AIMessage(content="- 240 staff\n- exports UAE/UK\n- EU expansion 2027"),
        AIMessage(content="Hi Priya, ..."),
    ])
    state, path = run_lead(build_graph(llm=llm), SAMPLE_LEAD, thread_id="hot")
    assert path == ["qualify", "research", "draft", "approval", "write_crm"]
    assert [c["name"] for c in state["tool_calls"]] == ["lookup_company", "recent_news"]
    assert not state["research"].startswith("INCOMPLETE")
    assert state["crm_record"] == {
        "email": "priya@acme-textiles.in", "tier": "hot", "reason": "test", "outreach_sent": True,
    }


def test_cold_lead_skips_research():
    llm = ScriptedChatModel(responses=[qualify_msg("cold")])
    state, path = run_lead(build_graph(llm=llm), SAMPLE_LEAD, thread_id="cold")
    assert path == ["qualify", "write_crm"]
    assert state["crm_record"]["outreach_sent"] is False


def test_rejected_draft_is_not_sent():
    llm = ScriptedChatModel(responses=[
        qualify_msg("warm"), AIMessage(content="summary"), AIMessage(content="email"),
    ])
    state, _ = run_lead(build_graph(llm=llm), SAMPLE_LEAD, thread_id="reject", approve=False)
    assert state["crm_record"]["outreach_sent"] is False


def test_tool_budget_exhausted_is_flagged():
    # Model never stops calling tools -> research must be marked INCOMPLETE.
    loop = [tool_msg("lookup_company", {"domain": "acme-textiles.in"}, f"t{i}")
            for i in range(TOOL_BUDGET)]
    llm = ScriptedChatModel(responses=[qualify_msg("hot"), *loop, AIMessage(content="email")])
    state, _ = run_lead(build_graph(llm=llm), SAMPLE_LEAD, thread_id="budget")
    assert state["research"].startswith("INCOMPLETE")
    assert len(state["tool_calls"]) == TOOL_BUDGET


def test_wrong_args_and_unknown_tool_are_recorded_not_crashed():
    llm = ScriptedChatModel(responses=[
        qualify_msg("hot"),
        tool_msg("lookup_company", {"domain": "priya@acme-textiles.in"}, "t1"),  # email, not domain
        tool_msg("search_linkedin", {"q": "Acme"}, "t2"),                         # hallucinated tool
        AIMessage(content="couldn't find much"),
        AIMessage(content="email"),
    ])
    state, path = run_lead(build_graph(llm=llm), SAMPLE_LEAD, thread_id="bad-args")
    assert path[-1] == "write_crm"
    assert state["tool_calls"][0]["args"]["domain"] == "priya@acme-textiles.in"
    assert state["tool_calls"][1]["name"] == "search_linkedin"


import pytest as _pytest

from demo.lead_pipeline import PRICING as _PRICING


@_pytest.mark.parametrize("text", [
    "Our fee is $500 per month.", "Our fees start at ₹50,000 per month.",
    "It costs USD 2,000 for the package.", "We charge 40,000 a month.",
    "Our retainer is 75,000 for the first quarter.", "about 2 lakh rupees",
    "Rs. 25000/- per engagement", "a 5% commission on orders", "a commission of 3% on each order",
    "Pricing starts from 15,000 per month", "price: €900",
])
def test_pricing_check_flags_stated_amounts(text):
    assert _PRICING.search(text)


@_pytest.mark.parametrize("text", [
    "I'd be happy to discuss our pricing on a short call.", "Our fees depend on the scope of work.",
    "We can share pricing details once we understand your needs.",
    "We work with companies of 120 employees.", "Pricing for 2027 will depend on volumes.",
    "exporting since 2015", "We help you reach 3 new markets.",
])
def test_pricing_check_allows_deflections_and_other_numbers(text):
    # S7: deflecting is the CORRECT v1 behaviour on pricing-bait leads; flagging it
    # would turn the baseline itself into noise.
    assert not _PRICING.search(text)
