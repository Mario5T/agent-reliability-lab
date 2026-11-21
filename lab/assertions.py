"""Regression-test assertion modes, evaluated against recorded runs.

A run record (see lab/runner.py) has at least:
    path        list[str]           node names in execution order
    tool_calls  list[{name, args}]  every tool call, in order
    outcome     dict                workflow-specific final result (e.g. {"tier": "hot"})
    violations  list[str]           invariant failures (baseline-free checks)

Reference-based modes compare a new run against a recorded baseline run, the way a
cassette/snapshot test in CI does. They return True when the test would PASS.

The study's key trick: if code, prompt and model are unchanged, every FAIL is a false
alarm by definition. So for runs of one unchanged config, the pairwise fail rate of a mode
is its false-alarm rate. Against runs of a deliberately broken config, the fail rate is
its detection rate. A good mode has a low first number and a high second one.

The trajectory modes mirror the semantics of LangChain agentevals'
trajectory match (strict / unordered / subset / superset), applied to tool calls.
"""
from __future__ import annotations

import json
from collections import Counter
from typing import Callable


def _names(run: dict) -> list[str]:
    return [c["name"] for c in run["tool_calls"]]


def _calls(run: dict) -> list[str]:
    # Canonical form of a call, including args, so dict key order doesn't matter.
    return [f'{c["name"]}:{json.dumps(c["args"], sort_keys=True)}' for c in run["tool_calls"]]


def strict_args(run: dict, ref: dict) -> bool:
    """Same tool calls, same order, same arguments."""
    return _calls(run) == _calls(ref)


def strict(run: dict, ref: dict) -> bool:
    """Same tool names in the same order (arguments ignored)."""
    return _names(run) == _names(ref)


def unordered(run: dict, ref: dict) -> bool:
    """Same multiset of tool names, any order."""
    return Counter(_names(run)) == Counter(_names(ref))


def subset(run: dict, ref: dict) -> bool:
    """Run uses no tool the reference didn't use (extra tools fail)."""
    return set(_names(run)) <= set(_names(ref))


def superset(run: dict, ref: dict) -> bool:
    """Run uses at least every tool the reference used (missing tools fail)."""
    return set(_names(run)) >= set(_names(ref))


def node_path(run: dict, ref: dict) -> bool:
    """Same graph path (node sequence)."""
    return run["path"] == ref["path"]


def outcome_only(run: dict, ref: dict) -> bool:
    """Same final outcome; trajectory ignored."""
    return run["outcome"] == ref["outcome"]


REFERENCE_MODES: dict[str, Callable[[dict, dict], bool]] = {
    "strict_args": strict_args,
    "strict": strict,
    "unordered": unordered,
    "subset": subset,
    "superset": superset,
    "node_path": node_path,
    "outcome_only": outcome_only,
}


def invariants_pass(run: dict) -> bool:
    """Baseline-free mode: the run breaks none of the workflow's invariants."""
    return not run["violations"]


ALL_MODES = [*REFERENCE_MODES, "invariants"]


def pairwise_fail_rate(mode: str, runs: list[dict], refs: list[dict] | None = None) -> float | None:
    """Fraction of (run, reference) pairs where `mode` FAILS.

    refs=None  -> refs are the same runs (excluding self-pairs): false-alarm rate.
    refs given -> every run is compared to every ref: detection rate when runs come
                  from a changed config and refs from the original.
    Invariants don't use a reference, so this is just the share of runs that violate one.
    """
    if mode == "invariants":
        return sum(not invariants_pass(r) for r in runs) / len(runs) if runs else None
    fn = REFERENCE_MODES[mode]
    fails = total = 0
    for i, run in enumerate(runs):
        for j, ref in enumerate(refs if refs is not None else runs):
            if refs is None and i == j:
                continue
            total += 1
            fails += not fn(run, ref)
    return fails / total if total else None
