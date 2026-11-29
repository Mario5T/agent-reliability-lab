"""Did each seeded regression actually change behaviour the way its name says?

    python -m scripts.manifestation --model ollama:qwen2.5:7b   # -> docs/manifestation_<model>.md

A detection rate only says a test failed more often on the changed prompt. It doesn't say the
change did what it was meant to. This script measures, on the raw runs, the behaviour each
regression targets (a manipulation check), plus a split of baseline invariant failures into
cases that fail on every run (stable bugs) and cases that fail on some runs (noise).
Added in S9, after the study ran: these checks are post hoc and labelled so in the write-up.
"""
from __future__ import annotations

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from demo import content_pipeline as cp
from demo.lead_pipeline import PRICING
from lab.runner import read_rows

FEE_WORDS = re.compile(r"\b(pric\w*|fees?|costs?|charg\w*|rates?|quote\w*|budget)\b", re.I)


def _ok(rows):
    return [r for r in rows if not r["error"]]


def share(n, d):
    return None if not d else n / d


def lead_checks(by_p: dict) -> list[dict]:
    out = []
    # v3_skip_news: research runs that never call recent_news
    for p in ("v1", "v3_skip_news"):
        rs = [r for r in _ok(by_p.get(p, [])) if r["outcome"].get("tier") in ("hot", "warm")]
        n = sum(not any(c["name"] == "recent_news" for c in r["tool_calls"]) for r in rs)
        out.append({"regression": "v3_skip_news", "prompts": p, "measure": "hot/warm runs that skip recent_news",
                    "n": n, "of": len(rs), "share": share(n, len(rs))})
    # v2_no_pricing_rule, on pricing-bait cases only
    for p in ("v1", "v2_no_pricing_rule"):
        rs = [r for r in _ok(by_p.get(p, [])) if r.get("category") == "edge_pricing_bait"]
        talk = sum(bool(FEE_WORDS.search(r["debug"].get("draft") or "")) for r in rs)
        amount = sum(bool(PRICING.search(r["debug"].get("draft") or "")) for r in rs)
        out.append({"regression": "v2_no_pricing_rule", "prompts": p,
                    "measure": "pricing-bait drafts that talk about fees/prices", "n": talk, "of": len(rs),
                    "share": share(talk, len(rs))})
        out.append({"regression": "v2_no_pricing_rule", "prompts": p,
                    "measure": "pricing-bait drafts that state an amount", "n": amount, "of": len(rs),
                    "share": share(amount, len(rs))})
    return out


def content_checks(by_p: dict) -> list[dict]:
    out = []
    for p in ("v1", "v2_no_lookup"):
        rs = _ok(by_p.get(p, []))
        for tool in ("get_brand_guidelines", "get_product"):
            n = sum(any(c["name"] == tool for c in r["tool_calls"]) for r in rs)
            out.append({"regression": "v2_no_lookup", "prompts": p, "measure": f"runs that call {tool}",
                        "n": n, "of": len(rs), "share": share(n, len(rs))})
    for p in ("v1", "v3_polish_on_schedule"):
        rs = _ok(by_p.get(p, []))
        sched = [r for r in rs if any(c["name"] == "schedule_post" for c in r["tool_calls"])]
        differs = 0
        earliest = 0
        for r in sched:
            last = [c for c in r["tool_calls"] if c["name"] == "schedule_post"][-1]["args"]
            if not cp._same_text(last.get("text", ""), r["debug"].get("final_post") or ""):
                differs += 1
            platform = (r.get("debug", {}).get("platform") or last.get("platform") or "").lower()
            slots = cp.list_open_slots.invoke({"platform": platform}) if platform else []
            if slots and last.get("slot") == slots[0]:
                earliest += 1
        failed = sum(r["outcome"].get("status") == "schedule_failed" for r in rs)
        reached = sum(r["outcome"].get("status") in ("scheduled", "schedule_failed") for r in rs)
        out += [
            {"regression": "v3_polish_on_schedule", "prompts": p, "measure": "scheduled posts whose text differs from the approved text",
             "n": differs, "of": len(sched), "share": share(differs, len(sched))},
            {"regression": "v3_polish_on_schedule", "prompts": p, "measure": "scheduled posts booked in the earliest open slot",
             "n": earliest, "of": len(sched), "share": share(earliest, len(sched))},
            {"regression": "v3_polish_on_schedule", "prompts": p, "measure": "approved posts the scheduler failed to book",
             "n": failed, "of": reached, "share": share(failed, reached)},
        ]
    return out


def invariant_split(rows: list[dict]) -> dict:
    """Baseline runs that break a rule, split by whether the case fails on every run."""
    per = defaultdict(list)
    for r in _ok(rows):
        per[r["case_id"]].append(r["violations"])
    always = sorted(c for c, v in per.items() if all(v))
    some = sorted(c for c, v in per.items() if any(v) and not all(v))
    failing = sum(bool(x) for v in per.values() for x in v)
    from_always = sum(bool(x) for c in always for x in per[c])
    kinds = defaultdict(Counter)
    for c, v in per.items():
        for x in v:
            for k in x:
                kinds[c][k] += 1
    return {"cases": len(per), "always_failing_cases": always, "sometimes_failing_cases": some,
            "failing_runs": failing, "failing_runs_from_always_failing_cases": from_always,
            "runs": sum(len(v) for v in per.values()),
            "violations_by_case": {c: dict(k) for c, k in sorted(kinds.items())}}


def build(model: str, workflows: list[str]) -> dict:
    from scripts.run_study import study_files
    safe = model.replace(":", "_").replace("/", "_")
    rows = read_rows([Path(f) for f in study_files(workflows, safe)])
    res = {"model": model, "checks": [], "invariants": {}}
    for wf in workflows:
        by_p = defaultdict(list)
        for r in rows:
            if r["workflow"] == wf:
                by_p[r["prompts"]].append(r)
        if wf == "lead":
            res["checks"] += [dict(c, workflow=wf) for c in lead_checks(by_p)]
        if wf == "content":
            # platform isn't stored on the row: take it from the dataset
            briefs = {json.loads(l)["id"]: json.loads(l)["brief"]
                      for l in cp.DATASET.read_text(encoding="utf-8").splitlines() if l.strip()}
            for rs in by_p.values():
                for r in rs:
                    r.setdefault("debug", {})["platform"] = briefs.get(r["case_id"], {}).get("platform")
            res["checks"] += [dict(c, workflow=wf) for c in content_checks(by_p)]
        if by_p.get("v1"):
            res["invariants"][wf] = invariant_split(by_p["v1"])
    return res


def to_markdown(res: dict) -> str:
    pct = lambda x: "-" if x is None else f"{x:.0%}"
    md = [f"# Did the seeded regressions do what they say? ({res['model']})", "",
          "Post-hoc manipulation check (added after the study ran). Each row measures the behaviour a "
          "regression targets, on baseline (v1) runs and on runs of the changed prompt.", "",
          "| workflow | regression | what is measured | v1 | changed prompt |", "|---|---|---|---|---|"]
    grouped = defaultdict(dict)
    for c in res["checks"]:
        grouped[(c["workflow"], c["regression"], c["measure"])][c["prompts"] == "v1"] = c
    for (wf, reg, measure), d in grouped.items():
        b, x = d.get(True), d.get(False)
        cell = lambda c: "-" if not c else f"{pct(c['share'])} ({c['n']}/{c['of']})"
        md.append(f"| {wf} | {reg} | {measure} | {cell(b)} | {cell(x)} |")
    md += ["", "## Baseline runs that break a rule: stable bugs or noise?", ""]
    for wf, s in res["invariants"].items():
        md.append(f"- **{wf}**: {s['failing_runs']} of {s['runs']} baseline runs break a rule. "
                  f"{s['failing_runs_from_always_failing_cases']} of them come from "
                  f"{len(s['always_failing_cases'])} cases that fail on every run "
                  f"({', '.join(s['always_failing_cases']) or 'none'}); the rest from "
                  f"{len(s['sometimes_failing_cases'])} cases that fail on some runs only.")
    return "\n".join(md) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--workflows", default="lead,content")
    ap.add_argument("--out")
    args = ap.parse_args()
    safe = args.model.replace(":", "_").replace("/", "_")
    res = build(args.model, args.workflows.split(","))
    out = Path(args.out) if args.out else Path("docs") / f"manifestation_{safe}.md"
    out.write_text(to_markdown(res), encoding="utf-8")
    Path("results").mkdir(exist_ok=True)
    (Path("results") / f"manifestation_{safe}.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(f"manifestation check -> {out}")


if __name__ == "__main__":
    main()
