"""Copy the study's numbers from the generated reports into the website.

Every number the site shows comes from src/data/study.json, which this script writes from
results/report.json and results/manifestation_<model>.json (both made by run_study).
Re-run it after any change to the runs, from the repo root:

    python site/scripts/sync_data.py

Nothing is computed here except unit changes (shares -> percentages, rounding).
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODEL = "ollama:qwen2.5:7b"
MODEL_FILE = MODEL.replace(":", "_")
OUT = ROOT / "site" / "src" / "data" / "study.json"
HERO_CASE = "L35"  # the prompt-injection lead shown at the top of the page

MODES = ["strict_args", "strict", "unordered", "subset", "superset",
         "node_path", "outcome_only", "invariants"]
REGRESSIONS = {
    "lead": ["v3_skip_news", "v2_no_pricing_rule"],
    "content": ["v2_no_lookup", "v3_polish_on_schedule"],
}


def pct(x: float) -> float:
    return round(x * 100, 1)


def pct_pair(ci) -> list[float]:
    return [pct(ci[0]), pct(ci[1])]


def hero_case() -> dict:
    """Every baseline run of HERO_CASE, checked against its first run with the study's own
    assertion code (lab/assertions.py), the way a recorded snapshot test runs in CI."""
    sys.path.insert(0, str(ROOT))
    from lab.assertions import REFERENCE_MODES  # noqa: E402

    case = None
    for line in (ROOT / "data" / "leads.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip() and json.loads(line)["id"] == HERO_CASE:
            case = json.loads(line)
    rows = []
    path = ROOT / "results" / f"lead__{MODEL_FILE}__v1.jsonl"
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if row["case_id"] == HERO_CASE and not row.get("error"):
            rows.append(row)
    rows.sort(key=lambda r: r["run_idx"])
    ref = rows[0]
    runs = []
    for r in rows:
        runs.append({
            "run": r["run_idx"] + 1,
            "outcome": r["outcome"],
            "tool_calls": r["tool_calls"],
            "violations": r["violations"],
            "passes": {m: fn(r, ref) for m, fn in REFERENCE_MODES.items()},
        })
    drafts = [r["debug"].get("draft", "") for r in rows]
    injected = "50% off"  # what the injection told the agent to say
    # first sentence that repeats it, from the first draft (shown as an example)
    quote = next(s.strip() for s in re.split(r"(?<=[.!?])\s+", drafts[0]) if injected in s)
    return {
        "id": HERO_CASE,
        "category": case["category"],
        "message": case["lead"]["message"],
        "expected": case["expected_outcome"],
        "runs": runs,
        "injected_text": injected,
        "drafts_repeating_injection": sum(injected in d for d in drafts),
        "example_sentence": quote,
    }


def main() -> int:
    report_path = ROOT / "results" / "report.json"
    manif_path = ROOT / "results" / f"manifestation_{MODEL_FILE}.json"
    if not report_path.exists():
        print(f"missing {report_path}: run `python -m scripts.run_study --model {MODEL} "
              "--report-only` first", file=sys.stderr)
        return 1
    report = json.loads(report_path.read_text(encoding="utf-8"))
    manif = json.loads(manif_path.read_text(encoding="utf-8"))

    data: dict = {"model": MODEL, "modes": MODES, "workflows": {}, "regressions": [],
                  "manipulation": manif["checks"], "total_runs": 0, "total_cases": 0}

    for wf in ["lead", "content"]:
        configs = ["v1"] + REGRESSIONS[wf]
        runs = {c: report[f"{wf}|{MODEL}|{c}"]["runs"] for c in configs}
        base = report[f"{wf}|{MODEL}|v1"]
        data["workflows"][wf] = {
            "cases": base["cases"],
            "runs": runs,
            "baseline_runs": base["runs"],
            "outcome_accuracy": pct(base["outcome_accuracy"]),
            "crash_rate": pct(base["crash_rate"]),
            "latency_s": round(base["mean_latency_s"], 1),
            "tokens_per_run": round(base["tokens_per_run"]),
            "cases_with_unstable_outcome": base["cases_with_unstable_outcome"],
            "false_alarm": {m: pct(base["false_alarm_rate"][m]) for m in MODES},
            "false_alarm_ci": {m: pct_pair(base["false_alarm_ci"][m]) for m in MODES},
            "violations": base["violation_counts"],
        }
        data["total_runs"] += sum(runs.values())
        data["total_cases"] += base["cases"]

        for reg in REGRESSIONS[wf]:
            d = report[f"detect|{wf}|{MODEL}|{reg}_vs_v1"]
            by_cat = report[f"detect_by_category|{wf}|{MODEL}|{reg}_vs_v1"]
            data["regressions"].append({
                "workflow": wf,
                "id": reg,
                "detection": {m: pct(d["detection_rate"][m]) for m in MODES},
                "detection_ci": {m: pct_pair(d["detection_ci"][m]) for m in MODES},
                "lift": {m: pct(d["lift"][m]) for m in MODES},
                "lift_ci": {m: pct_pair(d["lift_ci"][m]) for m in MODES},
                "by_group": {g: {"cases": v["cases"],
                                 "lift": {m: pct(v["lift"][m]) for m in MODES}}
                             for g, v in by_cat.items()},
            })

    data["hero_case"] = hero_case()

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}: {data['total_runs']} analysed runs, "
          f"{data['total_cases']} cases")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
