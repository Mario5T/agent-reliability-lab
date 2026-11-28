"""Build the results explorer: ONE self-contained HTML file over the study's run files.

    python -m scripts.explorer --model ollama:qwen2.5:7b        # -> docs/explorer_<model>.html
    python -m scripts.explorer --model fake:noisy               # demo on the fake model

Open the file by double-clicking it. No server, no internet, nothing to install: the data
is embedded in the page. It reads exactly the study's files (results/<wf>__<model>__<prompts>.jsonl),
never smoke-test or archived ones, and is rebuilt by run_study with every report.

What it shows: false-alarm and detection per assertion mode, lift per case group, a sortable
case table, and for any case every recorded run side by side (tools, path, outcome,
violations, the model's text), with identical trajectories grouped.
"""
from __future__ import annotations

import argparse
import json
import time
from collections import Counter
from pathlib import Path

from lab.analysis import (by_case, case_false_alarm, config_report, detection_by_category,
                          detection_report, category_groups)
from lab.assertions import ALL_MODES, pairwise_fail_rate
from lab.runner import load_cases, load_workflow, read_rows

TEMPLATE = Path(__file__).with_name("explorer_template.html")


def _ok(runs):
    return [r for r in runs if not r["error"]]


def _case_input(wf_name: str, case: dict) -> dict:
    if wf_name == "lead":
        lead = case.get("lead", {})
        return {"text": lead.get("message", ""),
                "fields": {k: lead.get(k) for k in ("name", "email", "company_domain")}}
    brief = case.get("brief", {})
    return {"text": brief.get("topic", ""),
            "fields": {k: brief.get(k) for k in ("platform", "sku", "allow_price")}}


def _slim(row: dict) -> dict:
    return {"case_id": row["case_id"], "prompts": row["prompts"], "run_idx": row["run_idx"],
            "error": (row.get("error") or None) and str(row["error"])[:300],
            "path": row.get("path", []), "tool_calls": row.get("tool_calls", []),
            "outcome": row.get("outcome"), "violations": row.get("violations", []),
            "debug": row.get("debug", {}), "latency_s": row.get("latency_s"),
            "tokens": sum(t.get("in", 0) + t.get("out", 0) for t in (row.get("tokens") or {}).values()),
            "key_fp": row.get("key_fp")}


def per_case_detection(base: list[dict], cand: list[dict]) -> dict:
    b, c = by_case(base), by_case(cand)
    out = {}
    for cid in sorted(set(b) & set(c)):
        cr, br = _ok(c[cid]), _ok(b[cid])
        if not cr or len(br) < 2:
            continue
        fa = case_false_alarm(br)
        det = {m: pairwise_fail_rate(m, cr, None if m == "invariants" else br) for m in ALL_MODES}
        out[cid] = {"detection": det,
                    "lift": {m: (None if det[m] is None or fa.get(m) is None else det[m] - fa[m])
                             for m in ALL_MODES}}
    return out


def build_data(model: str, workflows: list[str], files: list[str]) -> dict:
    rows = read_rows([Path(f) for f in files])
    data = {"model": model, "modes": ALL_MODES, "built_at": time.strftime("%Y-%m-%d %H:%M"),
            "fake": model.startswith("fake"), "files": files, "workflows": {}}
    for wf_name in workflows:
        wf = load_workflow(wf_name)
        cases = load_cases(wf.DATASET)
        wf_rows = [r for r in rows if r["workflow"] == wf_name and r["model"] == model]
        by_prompts = {p: [r for r in wf_rows if r["prompts"] == p] for p in wf.PROMPT_VERSIONS}
        expected = {c["id"]: c.get("expected_outcome") for c in cases}
        base = by_prompts.get("v1", [])
        configs = {p: config_report(rs, expected) for p, rs in by_prompts.items() if rs}
        for rep in configs.values():
            rep.pop("key_consistency", None)
        regressions = {}
        for p, rs in by_prompts.items():
            if p == "v1" or not rs or not base:
                continue
            regressions[p] = {"summary": detection_report(base, rs),
                              "by_group": detection_by_category(base, rs),
                              "per_case": per_case_detection(base, rs)}
        groups = category_groups([{"case_id": c["id"], "category": c.get("category")} for c in cases])
        data["workflows"][wf_name] = {
            "prompt_versions": list(wf.PROMPT_VERSIONS),
            "prompts_text": wf.PROMPT_VERSIONS,
            "cases": [{"id": c["id"], "category": c.get("category"), "group": groups.get(c["id"]),
                       "expected": c.get("expected_outcome"), "input": _case_input(wf_name, c)}
                      for c in cases],
            "configs": configs,
            "regressions": regressions,
            "runs": [_slim(r) for r in wf_rows],
            "code_versions": dict(Counter(r.get("code_fp") for r in wf_rows)),
        }
    return data


def render(data: dict) -> str:
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    blob = blob.replace("</", "<\\/").replace("<!--", "<\\!--")   # safe inside <script>
    return TEMPLATE.read_text(encoding="utf-8").replace("/*__DATA__*/null", blob, 1)


def build(model: str, workflows: list[str], out: Path) -> Path:
    from scripts.run_study import study_files      # exact study files, never smoke/archive
    safe = model.replace(":", "_").replace("/", "_")
    data = build_data(model, workflows, study_files(workflows, safe))
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render(data), encoding="utf-8")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--workflows", default="lead,content")
    ap.add_argument("--out", help="default: docs/explorer_<model>.html")
    args = ap.parse_args()
    safe = args.model.replace(":", "_").replace("/", "_")
    out = build(args.model, args.workflows.split(","),
                Path(args.out) if args.out else Path("docs") / f"explorer_{safe}.html")
    print(f"explorer -> {out}  (double-click to open)")


if __name__ == "__main__":
    main()
