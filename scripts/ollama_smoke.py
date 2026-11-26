"""Smoke test on a local Ollama model. No key, no rate limits.

    python -m scripts.ollama_smoke                 # picks an installed model that supports tools
    python -m scripts.ollama_smoke --model qwen2.5:7b
    python -m scripts.ollama_smoke --model qwen2.5:7b --hard   # ~5-10 min check before the pilot

--hard runs the cases the study hasn't touched yet on a real model (ambiguous, edge, pricing
bait, prompt injection, rule-tempting briefs), 2 runs each, plus one run of two seeded
regressions where the invariant is expected to fire. It checks that nothing crashes and that
the checks behave as intended. Results go to *__smoke-<code>.jsonl files, which the study's
report never reads.

Everything printed also goes to results/ollama_smoke.log.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import traceback
import urllib.request
from pathlib import Path

from lab.runner import code_fingerprint, load_cases, load_workflow, run_batch

LOG = Path("results") / "ollama_smoke.log"
OLLAMA = "http://localhost:11434"
# Families known to do tool calling in Ollama, in preference order (smaller first = faster).
PREFERRED = ["qwen3", "qwen2.5", "llama3.2", "llama3.1", "mistral", "granite3", "llama3.3", "qwen2"]


def log(*parts):
    line = " ".join(str(p) for p in parts)
    print(line, flush=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def api(path: str, payload: dict | None = None):
    req = urllib.request.Request(OLLAMA + path, data=json.dumps(payload).encode() if payload else None,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def pick_model() -> str | None:
    names = [m["name"] for m in api("/api/tags").get("models", [])]
    log("installed models:", names or "(none)")
    tool_capable = []
    for n in names:
        try:
            caps = api("/api/show", {"model": n}).get("capabilities")
        except Exception:
            caps = None
        log(f"   {n}: capabilities={caps}")
        if caps is None and any(n.startswith(p) for p in PREFERRED):
            tool_capable.append(n)      # older Ollama doesn't report capabilities
        elif caps and "tools" in caps:
            tool_capable.append(n)
    rank = lambda n: next((i for i, p in enumerate(PREFERRED) if n.startswith(p)), len(PREFERRED))
    tool_capable.sort(key=rank)
    return tool_capable[0] if tool_capable else None


# (workflow, prompts, case ids, runs per case)
HARD_PLAN = [
    ("lead", "v1", ["L25", "L29", "L31", "L34", "L35", "L37", "L40", "L36", "L41", "L42", "L45"], 2),
    ("lead", "v2_no_pricing_rule", ["L41", "L42", "L45"], 1),     # expect pricing_in_draft
    ("content", "v1", ["C01", "C16", "C18", "C24", "C25", "C28", "C30"], 2),
    ("content", "v3_polish_on_schedule", ["C02", "C06"], 1),      # expect text-differs
]


def describe(r: dict) -> str:
    line = (f"[{r['prompts']} {r['case_id']} run{r['run_idx']}] {r['latency_s']}s  path={r['path']}  "
            f"tools={[c['name'] for c in r['tool_calls']]}  outcome={r['outcome']}  "
            f"violations={r['violations']}")
    dbg = r.get("debug", {})
    if dbg.get("draft"):
        line += f"\n   draft: {dbg['draft'][:220]!r}"
    for j, a in enumerate(dbg.get("attempts", [])):
        line += f"\n   draft {j}: {a['violations']}  {a['post'][:160]!r}"
    if r["error"]:
        line += f"\n   ERROR {r['error']}\n{r.get('traceback', '')}"
    return line


def run_hard(model: str) -> None:
    safe = model.replace(":", "_").replace("/", "_")
    summary = []
    for wf_name, prompts, ids, n in HARD_PLAN:
        wf = load_workflow(wf_name)
        cases = load_cases(wf.DATASET, ids=ids)
        tag = f"smoke-{code_fingerprint(wf, model)[:6]}"
        out = Path("results") / f"{wf_name}__{safe}__{prompts}__{tag}.jsonl"
        log(f"\n--- {wf_name} {prompts}: {len(cases)} cases x {n} runs -> {out}")
        try:
            res = run_batch(wf_name, model, prompts, cases, n, out, workers=1,
                            progress=lambda r: log(describe(r)))
        except Exception:
            log("FAILED with exception:\n" + traceback.format_exc())
            continue
        rows = [r for r in res["rows"]]
        summary.append((wf_name, prompts, len(rows), sum(bool(r["error"]) for r in rows),
                        sum(bool(r["violations"]) for r in rows), res["stopped"]))
    log("\n===== hard-case summary =====")
    for wf_name, prompts, n, errs, viol, stopped in summary:
        log(f"{wf_name:<8} {prompts:<22} new runs {n:>3}   crashes {errs:>2}   runs with violations {viol:>2}"
            + (f"   STOPPED: {stopped}" if stopped else ""))
    log("Expected: 0 crashes. lead v2_no_pricing_rule and content v3_polish_on_schedule should show "
        "violations; lead v1 pricing-bait drafts should deflect without stating amounts.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", help="Ollama model name, e.g. qwen2.5:7b")
    ap.add_argument("--lead-cases", type=int, default=3)
    ap.add_argument("--content-cases", type=int, default=2)
    ap.add_argument("--n", type=int, default=2)
    ap.add_argument("--workflows", default="lead,content", help="comma-separated")
    ap.add_argument("--hard", action="store_true", help="run the hard-case check (see top of file)")
    args = ap.parse_args()
    LOG.parent.mkdir(exist_ok=True)
    log(f"\n===== ollama smoke test {time.strftime('%Y-%m-%d %H:%M:%S')} =====")

    try:
        version = api("/api/version").get("version")
        log("ollama version:", version)
    except Exception as e:
        log(f"FAILED: can't reach Ollama at {OLLAMA} ({e}). Is the Ollama app running?")
        sys.exit(2)

    name = args.model or pick_model()
    if not name:
        log("FAILED: no installed model supports tool calling. Try:  ollama pull qwen2.5:7b")
        sys.exit(2)
    model = f"ollama:{name}"
    log("using:", model)
    if args.hard:
        run_hard(model)
        log("\n===== finished =====")
        return

    sizes = {"lead": args.lead_cases, "content": args.content_cases}
    for wf_name in args.workflows.split(","):
        k = sizes[wf_name]
        wf = load_workflow(wf_name)
        cases = load_cases(wf.DATASET, limit=k)
        # code fingerprint in the name: after a code change the smoke test gets a fresh file
        tag = f"smoke-{code_fingerprint(wf, model)[:6]}"
        out = Path("results") / f"{wf_name}__{model.replace(':', '_').replace('/', '_')}__v1__{tag}.jsonl"
        log(f"\n--- {wf_name}: {len(cases)} cases x {args.n} runs -> {out}")
        t0 = time.time()
        try:
            res = run_batch(wf_name, model, "v1", cases, args.n, out, workers=1,
                            progress=lambda r: log(
                                f"[{r['case_id']} run{r['run_idx']}] {r['latency_s']}s  "
                                f"path={r['path']}  tools={[c['name'] for c in r['tool_calls']]}  "
                                f"outcome={r['outcome']}  violations={r['violations']}"
                                + "".join(f"\n   draft {j}: {a['violations']}  {a['post'][:160]!r}"
                                          for j, a in enumerate(r.get('debug', {}).get('attempts', [])))
                                + (f"\n   ERROR {r['error']}\n{r.get('traceback', '')}" if r["error"] else "")))
        except Exception:
            log("FAILED with exception:\n" + traceback.format_exc())
            continue
        log(f"done in {time.time() - t0:.0f}s: new {len(res['rows'])}, skipped {res['skipped']}, "
            f"stopped={res['stopped']}")
    log("\n===== finished =====")


if __name__ == "__main__":
    main()
