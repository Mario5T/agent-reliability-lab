"""Run the whole study for one model, then write the results tables.

    python -m scripts.run_study --model ollama:qwen2.5:7b
    python -m scripts.run_study --model ollama:qwen2.5:7b --report-only   # tables from runs so far

Plan (per workflow): baseline v1 x 10 runs per case, every seeded regression x 5 runs.

It runs in two passes so a stop at any point still leaves something usable:
  pass 1 (pilot): every step at a small n (baseline 3, regressions 2), then writes
                  docs/results_<model>_pilot.md. Every table exists, with wide CIs.
  pass 2 (full):  tops every step up to the full n, then writes docs/results_<model>.md.
Within a step, runs go round-robin over cases, so a half-done step is still balanced.

Fully resumable: stop it any time (close the window, laptop sleeps, key runs out) and run
the same command again. Finished runs are never redone; pass 1 skips what pass 2 already did.

Progress goes to results/study.log. Each report also gets SVG figures in docs/figures/<report>/
and rebuilds the results explorer, docs/explorer_<model>.html (double-click to open).
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

from lab.providers import DEFAULT_RPM, ConfigError
from lab.runner import ConsistencyError, load_cases, load_workflow, read_rows, run_batch

LOG = Path("results") / "study.log"
MODEL_OF: dict[str, str] = {}   # safe file name -> model string, for the explorer


def log(*parts):
    line = f"[{time.strftime('%H:%M:%S')}] " + " ".join(str(p) for p in parts)
    print(line, flush=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def study_files(workflows: list[str], safe: str) -> list[str]:
    """Exactly the study's results files. A glob like results/*__<model>__*.jsonl would also
    pick up smoke-test files (e.g. ..._v1__smoke.jsonl), whose rows carry prompts=v1 and
    would be mixed into the baseline."""
    files = []
    for wf_name in workflows:
        for prompts in load_workflow(wf_name).PROMPT_VERSIONS:
            f = Path("results") / f"{wf_name}__{safe}__{prompts}.jsonl"
            if f.exists():
                files.append(str(f))
    return files


def study_complete(plan, safe: str) -> bool:
    """Every step of the plan has all its runs (provider-error rows don't count)."""
    for wf_name, prompts, n in plan:
        cases = load_cases(load_workflow(wf_name).DATASET)
        rows = read_rows([Path("results") / f"{wf_name}__{safe}__{prompts}.jsonl"])
        have = {(r["case_id"], r["run_idx"]) for r in rows}
        if any((c["id"], i) not in have for c in cases for i in range(n)):
            return False
    return True


def write_report(workflows: list[str], safe: str, md: Path) -> None:
    files = study_files(workflows, safe)
    if not files:
        log("   no results files yet, nothing to report")
        return
    log(f"   writing {md} from {len(files)} files")
    subprocess.run([sys.executable, "-m", "scripts.analyze", *files,
                    "--baseline", "v1", "--by-category", "--markdown", str(md)], check=False)
    subprocess.run([sys.executable, "-m", "scripts.figures", "--out", str(md.parent / "figures" / md.stem),
                    "--md", str(md)], check=False)
    subprocess.run([sys.executable, "-m", "scripts.explorer", "--model", MODEL_OF.get(safe, safe),
                    "--workflows", ",".join(workflows)], check=False)
    subprocess.run([sys.executable, "-m", "scripts.manifestation", "--model", MODEL_OF.get(safe, safe),
                    "--workflows", ",".join(workflows)], check=False)


def build_plan(workflows: list[str], baseline_n: int, regression_n: int) -> list[tuple[str, str, int]]:
    plan = []
    for wf_name in workflows:
        wf = load_workflow(wf_name)
        for prompts in wf.PROMPT_VERSIONS:
            plan.append((wf_name, prompts, baseline_n if prompts == "v1" else regression_n))
    return plan


def run_pass(label: str, plan, args, safe: str) -> None:
    for step, (wf_name, prompts, n) in enumerate(plan, 1):
        wf = load_workflow(wf_name)
        cases = load_cases(wf.DATASET)
        out = Path("results") / f"{wf_name}__{safe}__{prompts}.jsonl"
        log(f"--- {label}, step {step}/{len(plan)}: {wf_name} {prompts}: {len(cases)} cases x {n} runs -> {out}")
        t0, done = time.time(), [0]

        def progress(r):
            done[0] += 1
            if done[0] % 10 == 0 or r["error"]:
                rate = (time.time() - t0) / done[0]
                log(f"   {done[0]} new runs, {rate:.1f}s/run"
                    + (f"  last ERROR {r['case_id']}: {r['error'][:150]}" if r["error"] else ""))

        def on_retry(kind, attempt, delay):
            log(f"   provider {kind}, waiting {delay:.0f}s (attempt {attempt})")

        try:
            res = run_batch(wf_name, args.model, prompts, cases, n, out, workers=args.workers,
                            progress=progress, rpm=args.rpm, on_retry=on_retry)
        except (ConfigError, ConsistencyError) as e:
            log(f"ERROR: {e}")
            sys.exit(2)
        log(f"   step done: {len(res['rows'])} new, {res['skipped']} already done, "
            f"{res['missing']} missing, {time.time() - t0:.0f}s")
        if res["stopped"]:
            log(f"STOPPED: {res['stopped']}. Run the same command again to continue.")
            sys.exit(3)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--workflows", default="lead,content")
    ap.add_argument("--baseline-n", type=int, default=10)
    ap.add_argument("--regression-n", type=int, default=5)
    ap.add_argument("--pilot-baseline-n", type=int, default=3)
    ap.add_argument("--pilot-regression-n", type=int, default=2)
    ap.add_argument("--no-pilot", action="store_true", help="skip pass 1, go straight to the full plan")
    ap.add_argument("--report-only", action="store_true",
                    help="run nothing; write the report from the runs so far (docs/results_<model>.md "
                         "if the plan is complete, else ..._partial.md)")
    ap.add_argument("--workers", type=int, default=1, help="1 for local Ollama")
    ap.add_argument("--rpm", type=float, default=DEFAULT_RPM)
    args = ap.parse_args()
    LOG.parent.mkdir(exist_ok=True)
    safe = args.model.replace(":", "_").replace("/", "_")
    MODEL_OF[safe] = args.model
    workflows = args.workflows.split(",")

    if args.report_only:
        done = study_complete(build_plan(workflows, args.baseline_n, args.regression_n), safe)
        write_report(workflows, safe, Path("docs") / f"results_{safe}{'' if done else '_partial'}.md")
        return

    log(f"===== study start: {args.model} =====")
    if not args.no_pilot:
        run_pass("pass 1/2 (pilot)",
                 build_plan(workflows, args.pilot_baseline_n, args.pilot_regression_n), args, safe)
        log("===== pilot pass done =====")
        write_report(workflows, safe, Path("docs") / f"results_{safe}_pilot.md")
    run_pass("pass 2/2 (full)", build_plan(workflows, args.baseline_n, args.regression_n), args, safe)
    log("===== all runs done =====")
    write_report(workflows, safe, Path("docs") / f"results_{safe}.md")
    log("===== study finished =====")


if __name__ == "__main__":
    main()
