"""Run a workflow's test cases N times each and record every run.

Examples:
    # dry run, no key needed
    python -m scripts.run_repeats --workflow lead --model fake:noisy --n 3

    # smoke test on a free key (put the key in .env first)
    python -m scripts.run_repeats --workflow lead --model groq:<model> --limit 3 --n 3

    # full baseline, then a deliberately broken prompt version
    python -m scripts.run_repeats --workflow lead --model groq:<model> --n 10 --prompts v1
    python -m scripts.run_repeats --workflow lead --model groq:<model> --n 5 --prompts v3_skip_news

Free keys run out. That's fine: when a key hits its limit the batch stops cleanly, keeps
every finished run, and tells you. Swap the key in .env and run the SAME command again;
it only does the runs that are still missing. Keep the model string the same.

Rows go to results/<workflow>__<model>__<prompts>[__<tag>].jsonl.
Then: python -m scripts.analyze "results/<file>.jsonl"
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from lab.providers import DEFAULT_RPM, ConfigError
from lab.runner import WORKFLOWS, ConsistencyError, load_cases, load_workflow, run_batch


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workflow", default="lead", choices=list(WORKFLOWS))
    ap.add_argument("--model", required=True, help="<provider>:<model>, e.g. groq:<model> or fake:noisy")
    ap.add_argument("--prompts", default="v1")
    ap.add_argument("--n", type=int, default=10, help="target runs per case (already-done runs are kept)")
    ap.add_argument("--limit", type=int, help="only the first K cases")
    ap.add_argument("--ids", help="comma-separated case ids, e.g. L01,L35")
    ap.add_argument("--workers", type=int, default=2, help="parallel runs")
    ap.add_argument("--rpm", type=float, default=DEFAULT_RPM,
                    help=f"max model requests per minute, all workers together (default {DEFAULT_RPM}). "
                         "Set it below your free tier's limit.")
    ap.add_argument("--tag", help="suffix for the results file, e.g. after changing code or cases")
    args = ap.parse_args()

    wf = load_workflow(args.workflow)
    if args.prompts not in wf.PROMPT_VERSIONS:
        ap.error(f"--prompts must be one of {list(wf.PROMPT_VERSIONS)}")
    cases = load_cases(wf.DATASET, ids=args.ids.split(",") if args.ids else None, limit=args.limit)
    safe_model = args.model.replace(":", "_").replace("/", "_")
    name = f"{args.workflow}__{safe_model}__{args.prompts}" + (f"__{args.tag}" if args.tag else "")
    out = Path("results") / f"{name}.jsonl"

    total = len(cases) * args.n
    count = 0

    def progress(row):
        nonlocal count
        count += 1
        status = row["error"] or (",".join(row["violations"]) or "ok")
        print(f"[{count}] {row['case_id']} run{row['run_idx']}  {row['outcome']}  "
              f"tools={[c['name'] for c in row['tool_calls']]}  {status}", flush=True)

    def on_retry(kind, attempt, delay):
        print(f"   provider {kind}, waiting {delay:.0f}s (attempt {attempt})", flush=True)

    print(f"{len(cases)} cases x {args.n} runs = {total} target runs -> {out}")
    try:
        res = run_batch(args.workflow, args.model, args.prompts, cases, args.n, out,
                        workers=args.workers, progress=progress, rpm=args.rpm, on_retry=on_retry)
    except (ConfigError, ConsistencyError) as e:
        print(f"\nERROR: {e}")
        sys.exit(2)

    print(f"\nalready done before: {res['skipped']}   new this time: {len(res['rows'])}   "
          f"still missing: {res['missing']}")
    if res["stopped"]:
        print(f"\nSTOPPED: {res['stopped']}")
        print("Every finished run is saved. Fix or swap the key in .env (same model!), then run "
              "the exact same command again to continue.")
        sys.exit(3)
    print(f"Done. Analyse with:  python -m scripts.analyze \"{out}\"")


if __name__ == "__main__":
    main()
