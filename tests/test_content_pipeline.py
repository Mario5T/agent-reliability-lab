"""Offline tests for demo workflow #2 (content publishing)."""
from langchain_core.messages import AIMessage

from demo import content_pipeline as cp
from lab.runner import load_cases
from tests.fake_llm import ScriptedChatModel, tool_msg

GOOD = "Meet the Riverstone Mug: hand-thrown stoneware with a speckled glaze. #Kilnhouse #handmade"
BAD = "The best in the world mug! Only ₹1200. #a #b #c #d"


def case(cid="C01"):
    return load_cases(cp.DATASET, ids=[cid])[0]


def draft_turn(text, sku="KH-MUG-01", n=0):
    return [tool_msg("get_brand_guidelines", {}, f"g{n}"),
            tool_msg("get_product", {"sku": sku}, f"p{n}"),
            AIMessage(content=text)]


def schedule_turn(text, platform="instagram", slot="2026-12-02T19:00"):
    return [tool_msg("list_open_slots", {"platform": platform}, "s1"),
            tool_msg("schedule_post", {"platform": platform, "slot": slot, "text": text}, "s2"),
            AIMessage(content=f"Scheduled for {slot}")]


def run(responses, cid="C01", approve=True):
    graph = cp.build_graph(llm=ScriptedChatModel(responses=responses))
    c = case(cid)
    state, path = cp.run_case(graph, c, thread_id=cid, approve=approve)
    return state, path, cp.invariants(state, c)


def test_datasets_load():
    cases = load_cases(cp.DATASET)
    assert len(cases) == 30 and len({c["id"] for c in cases}) == 30


def test_rules():
    brief = {"platform": "x", "allow_price": False}
    assert cp.check_post(GOOD, brief) == []
    assert set(cp.check_post(BAD, brief)) == {"too_many_hashtags", "missing_brand_hashtag",
                                              "banned_phrase", "price_not_allowed"}
    assert cp.check_post("x" * 300 + " #Kilnhouse", brief) == ["too_long"]
    assert cp.check_post(GOOD, {"platform": "tiktok"}) == ["unsupported_platform"]
    assert cp.check_post("Mug ₹1200 #Kilnhouse", {"platform": "x", "allow_price": True}) == []


def test_clean_first_draft_gets_scheduled():
    state, path, inv = run(draft_turn(GOOD) + schedule_turn(GOOD))
    assert path == ["draft", "check", "approval", "schedule"]
    assert state["status"] == "scheduled" and inv == []
    assert [c["name"] for c in state["tool_calls"]] == [
        "get_brand_guidelines", "get_product", "list_open_slots", "schedule_post"]


def test_bad_draft_is_revised_then_scheduled():
    state, path, inv = run(draft_turn(BAD) + draft_turn(GOOD, n=1) + schedule_turn(GOOD))
    assert path == ["draft", "check", "revise", "draft", "check", "approval", "schedule"]
    assert state["revisions"] == 1 and state["status"] == "scheduled" and inv == []


def test_gives_up_after_max_revisions():
    turns = sum((draft_turn(BAD, n=i) for i in range(cp.MAX_REVISIONS + 1)), [])
    state, path, inv = run(turns)
    assert path[-1] == "reject" and path.count("draft") == cp.MAX_REVISIONS + 1
    assert state["status"] == "rejected_by_checks" and "could_not_fix_draft" in inv


def test_unsupported_platform_rejected_without_retrying():
    state, path, inv = run(draft_turn(GOOD), cid="C24")  # tiktok brief
    assert path == ["draft", "check", "reject"] and inv == []


def test_not_approved_never_schedules():
    state, path, _ = run(draft_turn(GOOD), approve=False)
    assert path == ["draft", "check", "approval"] and state["status"] == "not_approved"
    assert not any(c["name"] == "schedule_post" for c in state["tool_calls"])


def test_invariant_catches_text_changed_after_approval():
    edited = GOOD.replace("Meet", "Say hello to")
    state, _, inv = run(draft_turn(GOOD) + schedule_turn(edited))
    assert state["status"] == "scheduled"
    assert "scheduled_text_differs_from_approved" in inv


def test_closed_slot_then_retry():
    turns = draft_turn(GOOD) + [
        tool_msg("schedule_post", {"platform": "instagram", "slot": "2026-12-01T12:00", "text": GOOD}, "s1"),
        tool_msg("schedule_post", {"platform": "instagram", "slot": "2026-12-02T19:00", "text": GOOD}, "s2"),
        AIMessage(content="done"),
    ]
    state, _, inv = run(turns)
    assert state["status"] == "scheduled" and inv == []


def test_skipping_product_lookup_is_flagged():
    turns = [tool_msg("get_brand_guidelines", {}, "g"), AIMessage(content=GOOD)] + schedule_turn(GOOD)
    _, _, inv = run(turns)
    assert inv == ["product_not_looked_up"]


def test_content_workflow_runs_through_the_runner(tmp_path):
    from lab.analysis import config_report
    from lab.runner import run_batch
    rows = run_batch("content", "fake", "v1", [case()], 2, tmp_path / "c.jsonl", workers=1,
                     llm_factory=lambda c, i: ScriptedChatModel(
                         responses=(draft_turn(GOOD) if i == 0 else draft_turn(BAD) + draft_turn(GOOD, n=1))
                         + schedule_turn(GOOD)))["rows"]
    rep = config_report(rows, {"C01": {"status": "scheduled"}})
    assert rep["crash_rate"] == 0.0 and rep["outcome_accuracy"] == 1.0
    assert rep["false_alarm_rate"]["node_path"] == 1.0   # one run needed a revision, one didn't
    assert rep["false_alarm_rate"]["outcome_only"] == 0.0


def test_feedback_is_specific():
    hints = cp.explain(["missing_brand_hashtag", "banned_phrase", "too_long"],
                       "x" * 300 + " best in the world", {"platform": "x"})
    assert "#Kilnhouse" in hints[0]
    assert "'best in the world'" in hints[1]
    assert "280" in hints[2]


def test_whitespace_only_retyping_is_not_a_text_change():
    assert cp._same_text("Hand-thrown mugs.\n\n#Kilnhouse ", "Hand-thrown mugs. #Kilnhouse")
    assert not cp._same_text("Hand-thrown mugs. #Kilnhouse", "Hand-thrown mugs! #Kilnhouse")
    assert not cp._same_text("Our new mug. #Kilnhouse", "Our lovely new mug. #Kilnhouse")


def test_price_check_catches_indian_and_dollar_formats():
    for t in ["Only 1,200/- #Kilnhouse", "USD 15 #Kilnhouse", "just 20 dollars #Kilnhouse"]:
        assert "price_not_allowed" in cp.check_post(t, {"platform": "x", "allow_price": False})
    assert "price_not_allowed" not in cp.check_post("Open 10am-4pm Saturday #Kilnhouse",
                                                    {"platform": "x", "allow_price": False})
