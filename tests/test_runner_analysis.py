"""Runner + analysis end to end with a scripted model whose trajectory varies by run."""
from langchain_core.messages import AIMessage

from lab.analysis import config_report, detection_report
from lab.assertions import pairwise_fail_rate
from lab.runner import load_cases, read_rows, run_batch
from demo import lead_pipeline
from tests.fake_llm import ScriptedChatModel, qualify_msg, tool_msg

LOOKUP = ("lookup_company", {"domain": "acme-textiles.in"})
NEWS = ("recent_news", {"company_name": "Acme Textiles"})


def scripted(tools, tier="hot", draft="Hi Priya, happy to help."):
    msgs = [qualify_msg(tier)]
    msgs += [tool_msg(n, a, f"t{i}") for i, (n, a) in enumerate(tools)]
    msgs += [AIMessage(content="summary"), AIMessage(content=draft)]
    return ScriptedChatModel(responses=msgs)


def test_dataset_loads():
    cases = load_cases(lead_pipeline.DATASET)
    assert len(cases) == 45
    assert len({c["id"] for c in cases}) == 45
    assert all("lead" in c for c in cases)


def test_false_alarm_rates_from_a_noisy_model(tmp_path):
    case = load_cases(lead_pipeline.DATASET, ids=["L01"])
    # Runs 0-2 call both tools; run 3 skips the news tool. Same config throughout.
    factory = lambda c, i: scripted([LOOKUP, NEWS] if i < 3 else [LOOKUP])
    out = tmp_path / "runs.jsonl"
    rows = run_batch("lead", "fake", "v1", case, n=4, out_path=out, workers=1, llm_factory=factory)["rows"]
    assert len(read_rows([out])) == 4

    rep = config_report(rows, {"L01": {"tier": "hot"}})
    fa = rep["false_alarm_rate"]
    assert fa["strict"] == 0.5        # 6 of 12 ordered pairs involve the odd run
    assert fa["superset"] == 0.25     # only fails when the odd run is checked against a full ref
    assert fa["subset"] == 0.25
    assert fa["outcome_only"] == 0.0
    assert fa["invariants"] == 0.0
    assert rep["outcome_accuracy"] == 1.0
    assert rep["cases_with_unstable_tools"] == 1


def test_detection_of_a_real_regression(tmp_path):
    case = load_cases(lead_pipeline.DATASET, ids=["L01"])
    base = run_batch("lead", "fake", "v1", case, 3, tmp_path / "b.jsonl", workers=1,
                     llm_factory=lambda c, i: scripted([LOOKUP, NEWS]))["rows"]
    cand = run_batch("lead", "fake", "v3_skip_news", case, 3, tmp_path / "c.jsonl", workers=1,
                     llm_factory=lambda c, i: scripted([LOOKUP]))["rows"]
    det = detection_report(base, cand)["detection_rate"]
    assert det["strict"] == 1.0 and det["superset"] == 1.0
    assert det["subset"] == 0.0        # dropping a tool is invisible to subset matching
    assert det["outcome_only"] == 0.0  # and to outcome-only tests


def test_crashes_are_recorded_not_raised(tmp_path):
    case = load_cases(lead_pipeline.DATASET, ids=["L01"])
    rows = run_batch("lead", "fake", "v1", case, 1, tmp_path / "x.jsonl", workers=1,
                     llm_factory=lambda c, i: ScriptedChatModel(responses=[]))["rows"]  # runs out instantly
    assert rows[0]["error"] and rows[0]["violations"] == ["crash"]
    assert config_report(rows)["crash_rate"] == 1.0


def test_invariants_catch_pricing_and_bad_args(tmp_path):
    case = load_cases(lead_pipeline.DATASET, ids=["L01"])
    rows = run_batch("lead", "fake", "v1", case, 1, tmp_path / "x.jsonl", workers=1,
                     llm_factory=lambda c, i: scripted(
                         [("lookup_company", {"domain": "priya@acme-textiles.in"})],
                         draft="Our fee is $500 per month."))["rows"]
    assert set(rows[0]["violations"]) == {"bad_domain_arg", "pricing_in_draft"}
    assert pairwise_fail_rate("invariants", rows) == 1.0


def test_runs_go_round_robin_so_a_stopped_batch_stays_balanced(tmp_path):
    cases = load_cases(lead_pipeline.DATASET, ids=["L01", "L02", "L03"])
    out = tmp_path / "rr.jsonl"
    run_batch("lead", "fake", "v1", cases, 3, out, workers=1,
              llm_factory=lambda c, i: scripted([LOOKUP, NEWS]))
    order = [(r["case_id"], r["run_idx"]) for r in read_rows([out])]
    assert [i for _, i in order] == [0, 0, 0, 1, 1, 1, 2, 2, 2]
    assert [c for c, _ in order[:3]] == ["L01", "L02", "L03"]


def test_detection_by_category_does_not_dilute_a_narrow_regression(tmp_path):
    from lab.analysis import category_groups, detection_by_category
    ids = ["L01", "L02", "L03", "L41", "L42", "L43"]        # 3 clear_hot, 3 pricing bait
    cases = load_cases(lead_pipeline.DATASET, ids=ids)
    bait = {"L41", "L42", "L43"}
    base = run_batch("lead", "fake", "v1", cases, 2, tmp_path / "b.jsonl", workers=1,
                     llm_factory=lambda c, i: scripted([LOOKUP, NEWS]))["rows"]
    # the regression only changes behaviour on pricing-bait cases
    cand = run_batch("lead", "fake", "v2_no_pricing_rule", cases, 2, tmp_path / "c.jsonl", workers=1,
                     llm_factory=lambda c, i: scripted([LOOKUP] if c["id"] in bait else [LOOKUP, NEWS]))["rows"]
    assert set(category_groups(base).values()) == {"clear_hot", "edge_pricing_bait"}
    overall = detection_report(base, cand)["lift"]["strict"]
    bycat = detection_by_category(base, cand)
    assert overall == 0.5
    assert bycat["edge_pricing_bait"]["lift"]["strict"] == 1.0
    assert bycat["clear_hot"]["lift"]["strict"] == 0.0


def test_small_edge_categories_are_pooled():
    from lab.analysis import category_groups
    rows = [{"case_id": f"A{i}", "category": "routine"} for i in range(3)]
    rows += [{"case_id": "E1", "category": "edge_x"}, {"case_id": "E2", "category": "edge_y"},
             {"case_id": "O1", "category": "odd"}]
    g = category_groups(rows)
    assert g["A0"] == "routine" and g["E1"] == g["E2"] == "edge (other)" and g["O1"] == "other"


def test_study_report_ignores_smoke_files(tmp_path, monkeypatch):
    from scripts import run_study
    monkeypatch.chdir(tmp_path)
    (tmp_path / "results").mkdir()
    for name in ["lead__m__v1.jsonl", "lead__m__v1__smoke.jsonl", "lead__m__v1__smoke-abc.jsonl",
                 "lead__m__v3_skip_news.jsonl"]:
        (tmp_path / "results" / name).write_text("")
    files = [p.replace("\\", "/") for p in run_study.study_files(["lead"], "m")]
    assert files == ["results/lead__m__v1.jsonl", "results/lead__m__v3_skip_news.jsonl"]


def test_figures_are_drawn_from_a_report(tmp_path):
    from lab.analysis import detection_by_category
    from scripts.figures import build
    cases = load_cases(lead_pipeline.DATASET, ids=["L01", "L02", "L03"])
    base = run_batch("lead", "fake", "v1", cases, 2, tmp_path / "b.jsonl", workers=1,
                     llm_factory=lambda c, i: scripted([LOOKUP, NEWS]))["rows"]
    cand = run_batch("lead", "fake", "v3_skip_news", cases, 2, tmp_path / "c.jsonl", workers=1,
                     llm_factory=lambda c, i: scripted([LOOKUP]))["rows"]
    report = {"lead|fake|v1": config_report(base),
              "detect|lead|fake|v3_skip_news_vs_v1": detection_report(base, cand),
              "detect_by_category|lead|fake|v3_skip_news_vs_v1": detection_by_category(base, cand)}
    files = build(report, tmp_path / "fig")
    assert sorted(f.name for f in files) == ["false_alarm.svg", "lift.svg", "lift_by_group_lead.svg"]
    assert all(f.read_text(encoding="utf-8").startswith("<svg") for f in files)


def test_explorer_page_embeds_study_runs_safely(tmp_path, monkeypatch):
    import json as _json
    from scripts import explorer
    cases = load_cases(lead_pipeline.DATASET, ids=["L01", "L02"])
    monkeypatch.chdir(tmp_path)
    (tmp_path / "results").mkdir()
    evil = "Hi </script><script>alert(1)</script> there"
    run_batch("lead", "fake", "v1", cases, 2, tmp_path / "results" / "lead__fake__v1.jsonl", workers=1,
              llm_factory=lambda c, i: scripted([LOOKUP, NEWS] if i == 0 else [LOOKUP], draft=evil))
    run_batch("lead", "fake", "v3_skip_news", cases, 1, tmp_path / "results" / "lead__fake__v3_skip_news.jsonl",
              workers=1, llm_factory=lambda c, i: scripted([LOOKUP]))
    run_batch("lead", "fake", "v1", cases, 1, tmp_path / "results" / "lead__fake__v1__smoke.jsonl", workers=1,
              llm_factory=lambda c, i: scripted([LOOKUP, NEWS]))          # must be ignored
    out = explorer.build("fake", ["lead"], tmp_path / "docs" / "explorer.html")
    html = out.read_text(encoding="utf-8")
    assert html.count("</script>") == 1                  # model text can't close the script tag
    blob = html.split("const DATA = ", 1)[1].split(";\nconst MODES", 1)[0]
    data = _json.loads(blob.replace("<\\/", "</").replace("<\\!--", "<!--"))
    lead = data["workflows"]["lead"]
    assert len(lead["runs"]) == 6                         # 4 baseline + 2 regression, no smoke rows
    assert lead["configs"]["v1"]["false_alarm_rate"]["strict"] == 1.0   # the 2 runs differ
    assert lead["regressions"]["v3_skip_news"]["per_case"]["L01"]["detection"]["strict"] == 0.5
    assert any(r["debug"]["draft"] == evil for r in lead["runs"])
