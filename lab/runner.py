"""Run workflow test cases repeatedly and record one JSON row per run.

Built for free API keys:
  - Resumable: re-running the same command only does the runs that are still missing,
    so you can stop, swap the key in .env, and continue.
  - Provider failures (rate limit, quota, bad key, network, 5xx) are retried with backoff or
    stop the batch cleanly. They are never written as results, so they can't pollute the study.
  - Consistency guard: every row carries a fingerprint of the code + world data and of its
    test case. Appending runs made with different code, prompts or cases to an existing file
    is refused, because mixing them would corrupt the false-alarm numbers.
"""
from __future__ import annotations

import hashlib
import importlib
import inspect
import json
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Callable, Iterable

from lab.errors import FATAL, RETRYABLE, StopBatch, classify, classify_text

ROOT = Path(__file__).resolve().parent.parent

WORKFLOWS = {
    "lead": "demo.lead_pipeline",
    "content": "demo.content_pipeline",
}


def load_workflow(name: str):
    return importlib.import_module(WORKFLOWS[name])


def load_cases(path: Path, ids: Iterable[str] | None = None, limit: int | None = None) -> list[dict]:
    cases = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    if ids:
        wanted = set(ids)
        cases = [c for c in cases if c["id"] in wanted]
    return cases[:limit] if limit else cases


def read_rows(paths: Iterable[Path], keep_provider_errors: bool = False) -> list[dict]:
    """Read JSONL rows. A line cut off by closing the window mid-write is skipped (that run
    simply counts as not done and is redone on resume).

    Rows whose error is a provider/infrastructure failure (network, rate limit, ...) are
    skipped too: they say nothing about the agent, so they count as not done and are redone
    on resume. Such rows should never be written, but older code missed some error texts
    (S9: Windows "connection refused" while Ollama restarted). The file itself is never edited."""
    rows = []
    for p in paths:
        p = Path(p)
        if not p.exists():
            continue
        for line in p.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not keep_provider_errors and classify_text(row.get("error")) in (RETRYABLE | FATAL):
                continue
            rows.append(row)
    return rows


def _ensure_newline(path: Path) -> None:
    """If the file ends mid-line (killed during a write), start new rows on a fresh line."""
    if path.exists() and path.stat().st_size:
        with path.open("rb") as f:
            f.seek(-1, 2)
            last = f.read(1)
        if last != b"\n":
            with path.open("ab") as f:
                f.write(b"\n")

# --------------------------------------------------------------------------- fingerprints

def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:12]


def code_fingerprint(wf, model: str) -> str:
    """Hash of everything that decides agent behaviour except the test case itself:
    workflow code (incl. prompts), shared graph helpers, and the fake world data."""
    files = [Path(inspect.getfile(wf)), ROOT / "lab" / "graph_utils.py"]
    files += sorted((ROOT / "data").glob("*_world.json"))
    if model.startswith("fake:"):
        files.append(ROOT / "lab" / "fake_models.py")
    # normalise line endings so Windows/Linux checkouts hash the same
    return _sha(b"".join(f.read_bytes().replace(b"\r\n", b"\n") for f in files))


def case_fingerprint(case: dict) -> str:
    return _sha(json.dumps(case, sort_keys=True, ensure_ascii=False).encode())


class ConsistencyError(RuntimeError):
    pass


def check_consistency(existing: list[dict], meta: dict, cases: list[dict]) -> None:
    keys = [k for k in meta if k != "key_fp"]   # the key is allowed to change; nothing else is
    mine = []
    for r in existing:
        diff = [k for k in keys if r.get(k) != meta[k]]
        if diff:
            what = "code/prompts/world data" if diff == ["code_fp"] else ", ".join(diff)
            raise ConsistencyError(
                f"this results file was recorded with a different {what}. Mixing runs would "
                f"corrupt the false-alarm numbers. Use a new --tag (or rename the old file).")
        mine.append(r)
    fps = {c["id"]: case_fingerprint(c) for c in cases}
    changed = sorted({r["case_id"] for r in mine if r["case_id"] in fps and r.get("case_fp") != fps[r["case_id"]]})
    if changed:
        raise ConsistencyError(f"test cases changed since they were recorded: {changed[:10]}. "
                               f"Use a new --tag, or give changed cases new ids.")

# --------------------------------------------------------------------------- one run

def record_run(wf, graph, case: dict, run_idx: int, meta: dict) -> dict:
    """Run one case once. Agent errors become 'crash' rows (a real metric).
    Provider errors are re-raised so the caller can retry or stop."""
    from langchain_core.callbacks import get_usage_metadata_callback

    row = {**meta, "case_id": case["id"], "case_fp": case_fingerprint(case),
           "category": case.get("category"), "run_idx": run_idx}
    t0 = time.perf_counter()
    try:
        with get_usage_metadata_callback() as cb:
            state, path = wf.run_case(graph, case, thread_id=f"{case['id']}-{run_idx}-{time.time_ns()}")
        row.update({
            "error": None,
            "path": path,
            "tool_calls": state.get("tool_calls", []),
            "outcome": wf.outcome(state),
            "violations": wf.invariants(state, case),
            "debug": wf.debug(state) if hasattr(wf, "debug") else {},
            "served_models": sorted(cb.usage_metadata),
            "tokens": {m: {"in": u.get("input_tokens", 0), "out": u.get("output_tokens", 0)}
                       for m, u in cb.usage_metadata.items()},
        })
    except Exception as e:
        if classify(e):
            raise
        row.update({"error": f"{type(e).__name__}: {e}", "traceback": traceback.format_exc(limit=5),
                    "path": [], "tool_calls": [], "outcome": {}, "violations": ["crash"],
                    "served_models": [], "tokens": {}})
    row["latency_s"] = round(time.perf_counter() - t0, 3)
    row["recorded_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    return row


def run_guarded(fn: Callable[[], dict], stop: threading.Event) -> dict | None:
    """Run once. Single model calls already retry rate limits (lab.graph_utils.call_llm), so
    any provider error that reaches here means the key can't continue: stop the batch."""
    if stop.is_set():
        return None
    try:
        return fn()
    except Exception as e:
        kind = classify(e)
        if kind in FATAL:
            raise StopBatch(kind, str(e)[:300]) from e
        if kind in RETRYABLE:
            raise StopBatch(kind, f"still failing after retries: {str(e)[:200]}") from e
        raise


# --------------------------------------------------------------------------- batch

def run_batch(workflow: str, model: str, prompts: str, cases: list[dict], n: int,
              out_path: Path, workers: int = 4, llm_factory: Callable | None = None,
              progress: Callable[[dict], None] | None = None, rpm: float | None = None,
              retry_kwargs: dict | None = None, on_retry=None, key_fp: str | None = None) -> dict:
    """Make sure every case has n recorded runs in out_path (JSONL), doing only missing ones.

    llm_factory(case, run_idx) -> chat model, for offline tests (fresh graph per run).
    Otherwise one model (with one shared rate limiter) and one graph serve all threads.

    Returns {"rows": new rows, "skipped": already-done count, "stopped": reason or None,
             "missing": runs still to do}.
    """
    from lab.providers import DEFAULT_RPM, key_fingerprint, make_model

    wf = load_workflow(workflow)
    meta = {"workflow": workflow, "model": model, "prompts": prompts,
            "code_fp": code_fingerprint(wf, model),
            "key_fp": key_fp or ("test" if llm_factory else key_fingerprint(model))}
    existing = read_rows([out_path])
    check_consistency(existing, meta, cases)

    done = {(r["case_id"], r["run_idx"]) for r in existing}
    # Round-robin order (run 0 of every case, then run 1, ...): if a batch is stopped early,
    # every case has about the same number of runs instead of the first cases having all.
    todo = [(c, i) for i in range(n) for c in cases if (c["id"], i) not in done]
    skipped = sum(1 for c in cases for i in range(n) if (c["id"], i) in done)
    if not todo:
        return {"rows": [], "skipped": skipped, "stopped": None, "missing": 0}

    shared = None
    if not llm_factory:
        llm = make_model(model, rpm=DEFAULT_RPM if rpm is None else rpm)
        shared = wf.build_graph(model, llm=llm, prompts=prompts)

    from lab import graph_utils
    saved_policy = dict(graph_utils.RETRY_POLICY)
    graph_utils.RETRY_POLICY.update(retry_kwargs or {})
    if on_retry:
        graph_utils.RETRY_POLICY["on_retry"] = on_retry

    stop = threading.Event()
    stop_reason: list[str] = []
    lock = threading.Lock()
    rows: list[dict] = []
    out_path.parent.mkdir(parents=True, exist_ok=True)
    _ensure_newline(out_path)

    def job(case, i):
        def once():
            graph = (wf.build_graph(model, llm=llm_factory(case, i), prompts=prompts)
                     if llm_factory else shared)
            return record_run(wf, graph, case, i, meta)
        try:
            return run_guarded(once, stop)
        except StopBatch as e:
            with lock:
                if not stop.is_set():
                    stop_reason.append(str(e))
                stop.set()
            return None

    try:
        with out_path.open("a", encoding="utf-8") as f, ThreadPoolExecutor(max_workers=workers) as ex:
            futures = [ex.submit(job, c, i) for c, i in todo]
            for fut in as_completed(futures):
                row = fut.result()
                if row is None:
                    continue
                with lock:
                    rows.append(row)
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")
                    f.flush()
                if progress:
                    progress(row)
    finally:
        graph_utils.RETRY_POLICY.clear()
        graph_utils.RETRY_POLICY.update(saved_policy)
    return {"rows": rows, "skipped": skipped, "stopped": stop_reason[0] if stop_reason else None,
            "missing": len(todo) - len(rows)}
