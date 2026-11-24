"""The noisy fake model must drive every case of both workflows without crashing,
and the statistics helpers must behave."""
from lab.analysis import bootstrap_ci, config_report, detection_report
from lab.runner import load_cases, load_workflow, run_batch


def test_noisy_fake_runs_every_case_of_both_workflows(tmp_path):
    for wf_name in ["lead", "content"]:
        wf = load_workflow(wf_name)
        for prompts in wf.PROMPT_VERSIONS:
            rows = run_batch(wf_name, "fake:noisy:7", prompts, load_cases(wf.DATASET), 1,
                             tmp_path / f"{wf_name}_{prompts}.jsonl", workers=4)["rows"]
            crashes = [(r["case_id"], r["error"]) for r in rows if r["error"]]
            assert not crashes, crashes


def test_noisy_fake_actually_varies(tmp_path):
    wf = load_workflow("lead")
    rows = run_batch("lead", "fake:noisy:11", "v1", load_cases(wf.DATASET, limit=10), 8,
                     tmp_path / "x.jsonl", workers=1)["rows"]
    rep = config_report(rows)
    assert rep["cases_with_unstable_tools"] > 0
    assert 0 < rep["false_alarm_rate"]["strict"] < 1


def test_seeded_regression_shows_positive_lift(tmp_path):
    wf = load_workflow("content")
    cases = load_cases(wf.DATASET, limit=12)
    base = run_batch("content", "fake:noisy:1", "v1", cases, 4, tmp_path / "b.jsonl", workers=1)["rows"]
    cand = run_batch("content", "fake:noisy:2", "v3_polish_on_schedule", cases, 3,
                     tmp_path / "c.jsonl", workers=1)["rows"]
    det = detection_report(base, cand)
    assert det["lift"]["invariants"] > 0.3        # the text-edited-after-approval check fires
    assert abs(det["lift"]["outcome_only"]) < 1e-9  # outcome can't see this regression


def test_bootstrap_ci():
    assert bootstrap_ci([0.5]) is None
    lo, hi = bootstrap_ci([0.0, 1.0] * 20)
    assert lo < 0.5 < hi and 0.2 < lo and hi < 0.8
    assert bootstrap_ci([0.3] * 10) == [0.3, 0.3]
