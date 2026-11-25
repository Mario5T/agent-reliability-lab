"""Free-key behaviour: rate limits are retried, a dead key stops the batch cleanly, a new
key resumes exactly where the old one stopped, and nothing provider-related lands in results."""
import json
import threading
from typing import Any

import pytest
from langchain_core.messages import AIMessage

from lab.analysis import config_report
from lab.errors import classify
from lab.runner import ConsistencyError, load_cases, read_rows, run_batch
from demo import lead_pipeline
from tests.fake_llm import ScriptedChatModel, qualify_msg, tool_msg

NO_WAIT = {"base_delay": 0, "sleep": lambda s: None}


class ProviderError(Exception):
    pass


class FlakyModel(ScriptedChatModel):
    """Scripted model that raises provider errors on chosen global call numbers."""
    plan: Any = None

    def _generate(self, messages, stop=None, run_manager=None, **kw):
        with self.plan["lock"]:
            self.plan["calls"] += 1
            n = self.plan["calls"]
        err = self.plan["fail"](n)
        if err:
            raise ProviderError(err)
        return super()._generate(messages, stop, run_manager, **kw)


def good_responses():
    return [qualify_msg("hot"),
            tool_msg("lookup_company", {"domain": "acme-textiles.in"}, "t1"),
            AIMessage(content="summary"), AIMessage(content="Hi Priya")]


def factory(plan):
    return lambda case, i: FlakyModel(responses=good_responses(), plan=plan)


def new_plan(fail):
    return {"lock": threading.Lock(), "calls": 0, "fail": fail}


CASES = load_cases(lead_pipeline.DATASET, limit=3)


@pytest.mark.parametrize("msg,kind", [
    ("429 Please retry in 20s. quota_metric ... PerMinute, check billing", "rate_limit"),
    ("429 RESOURCE_EXHAUSTED GenerateRequestsPerDayPerProjectPerModel-FreeTier", "quota"),
    ("Error code: 429 - insufficient_quota", "quota"),
    ("Error code: 401 - Incorrect API key provided", "auth"),
    ("400 API key not valid. Please pass a valid API key.", "auth"),
    ("503 Service Unavailable: overloaded", "server"),
    ("Connection error.", "network"),
    ("KeyError: 'tier'", None),
])
def test_error_classification(msg, kind):
    assert classify(ProviderError(msg)) == kind


def test_rate_limits_are_retried_and_never_recorded(tmp_path):
    plan = new_plan(lambda n: "429 Too Many Requests" if n % 3 == 0 else None)
    res = run_batch("lead", "fake", "v1", CASES, 2, tmp_path / "r.jsonl", workers=1,
                    llm_factory=factory(plan), retry_kwargs=NO_WAIT)
    assert res["stopped"] is None and res["missing"] == 0
    rows = read_rows([tmp_path / "r.jsonl"])
    assert len(rows) == 6 and all(r["error"] is None for r in rows)
    assert config_report(rows)["crash_rate"] == 0.0


def test_dead_key_stops_then_new_key_resumes(tmp_path):
    out = tmp_path / "r.jsonl"
    # key A dies (daily quota) after a few calls
    plan_a = new_plan(lambda n: "429 quota exceeded: PerDay limit" if n > 9 else None)
    a = run_batch("lead", "fake", "v1", CASES, 3, out, workers=1, llm_factory=factory(plan_a),
                  retry_kwargs=NO_WAIT, key_fp="keyA")
    assert a["stopped"].startswith("quota") and a["missing"] > 0
    done_a = len(read_rows([out]))
    assert 0 < done_a < 9

    # same command, new key: only the missing runs happen
    plan_b = new_plan(lambda n: None)
    b = run_batch("lead", "fake", "v1", CASES, 3, out, workers=1, llm_factory=factory(plan_b),
                  retry_kwargs=NO_WAIT, key_fp="keyB")
    rows = read_rows([out])
    assert b["stopped"] is None and b["skipped"] == done_a and len(b["rows"]) == 9 - done_a
    assert sorted((r["case_id"], r["run_idx"]) for r in rows) == \
        sorted((c["id"], i) for c in CASES for i in range(3))   # no gaps, no duplicates
    assert {r["key_fp"] for r in rows} == {"keyA", "keyB"}
    assert all(r["error"] is None for r in rows)

    rep = config_report(rows)
    assert rep["keys_used"] == {"keyA": done_a, "keyB": 9 - done_a}
    kc = rep["key_consistency"]["strict"]
    assert kc["same_key"] == kc["cross_key"] == 0.0   # identical behaviour across keys

    # running again does nothing
    c = run_batch("lead", "fake", "v1", CASES, 3, out, workers=1, llm_factory=factory(plan_b),
                  key_fp="keyC")
    assert c["rows"] == [] and c["skipped"] == 9


def test_bad_key_stops_immediately(tmp_path):
    plan = new_plan(lambda n: "Error code: 401 - Incorrect API key provided")
    res = run_batch("lead", "fake", "v1", CASES, 2, tmp_path / "r.jsonl", workers=2,
                    llm_factory=factory(plan), retry_kwargs=NO_WAIT)
    assert res["stopped"].startswith("auth") and res["rows"] == []
    assert read_rows([tmp_path / "r.jsonl"]) == []


def test_rate_limit_that_never_clears_stops(tmp_path):
    plan = new_plan(lambda n: "429 rate limit")
    res = run_batch("lead", "fake", "v1", CASES[:1], 1, tmp_path / "r.jsonl", workers=1,
                    llm_factory=factory(plan), retry_kwargs={**NO_WAIT, "max_attempts": 3})
    assert res["stopped"].startswith("rate_limit") and plan["calls"] == 3


def test_refuses_to_mix_changed_cases(tmp_path):
    out = tmp_path / "r.jsonl"
    run_batch("lead", "fake", "v1", CASES, 1, out, workers=1, llm_factory=factory(new_plan(lambda n: None)))
    edited = json.loads(json.dumps(CASES))
    edited[0]["lead"]["message"] += " (edited)"
    with pytest.raises(ConsistencyError, match="test cases changed"):
        run_batch("lead", "fake", "v1", edited, 2, out, workers=1,
                  llm_factory=factory(new_plan(lambda n: None)))


def test_refuses_to_mix_changed_code(tmp_path):
    out = tmp_path / "r.jsonl"
    run_batch("lead", "fake", "v1", CASES, 1, out, workers=1, llm_factory=factory(new_plan(lambda n: None)))
    rows = read_rows([out])
    for r in rows:
        r["code_fp"] = "000000000000"   # pretend these were recorded with older code
    out.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    with pytest.raises(ConsistencyError, match="code/prompts/world data"):
        run_batch("lead", "fake", "v1", CASES, 2, out, workers=1,
                  llm_factory=factory(new_plan(lambda n: None)))


def test_window_closed_mid_write_is_recovered(tmp_path):
    out = tmp_path / "r.jsonl"
    run_batch("lead", "fake", "v1", CASES, 2, out, workers=1, llm_factory=factory(new_plan(lambda n: None)))
    text = out.read_text(encoding="utf-8")
    last = text.rstrip("\n").rsplit("\n", 1)[1]
    out.write_text(text[: len(text) - len(last) // 2 - 1], encoding="utf-8")   # cut the last row in half
    assert len(read_rows([out])) == 5                                            # broken row ignored
    res = run_batch("lead", "fake", "v1", CASES, 2, out, workers=1, llm_factory=factory(new_plan(lambda n: None)))
    assert len(res["rows"]) == 1                                                 # only that run is redone
    rows = read_rows([out])
    assert sorted((r["case_id"], r["run_idx"]) for r in rows) == sorted((c["id"], i) for c in CASES for i in range(2))


def test_stored_provider_errors_are_skipped_and_redone(tmp_path):
    import json as _json
    from lab.errors import classify_text
    assert classify_text("ConnectError: [WinError 10061] No connection could be made because the "
                         "target machine actively refused it") == "network"
    assert classify_text("ValueError: No data received from Ollama stream.") is None   # agent-stack crash
    out = tmp_path / "r.jsonl"
    plan = new_plan(lambda n: None)
    run_batch("lead", "fake", "v1", CASES, 1, out, workers=1, llm_factory=factory(plan), retry_kwargs=NO_WAIT)
    rows = [_json.loads(l) for l in out.read_text(encoding="utf-8").splitlines()]
    bad = dict(rows[0], error="ConnectError: [WinError 10061] No connection could be made", run_idx=1)
    with out.open("a", encoding="utf-8") as f:
        f.write(_json.dumps(bad) + "\n")
    assert len(read_rows([out])) == len(rows)                     # stale provider row ignored
    assert len(read_rows([out], keep_provider_errors=True)) == len(rows) + 1
    res = run_batch("lead", "fake", "v1", CASES, 2, out, workers=1, llm_factory=factory(new_plan(lambda n: None)),
                    retry_kwargs=NO_WAIT)
    assert len(res["rows"]) == len(CASES)                          # run_idx 1 redone for every case
    assert sorted((r["case_id"], r["run_idx"]) for r in read_rows([out])) == \
        sorted((c["id"], i) for c in CASES for i in range(2))
