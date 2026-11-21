"""Turn recorded runs into the study's numbers.

All rates are averaged per case first, then across cases, so a case with more runs
doesn't count more. Confidence intervals are 95% bootstrap intervals over cases.

Why "lift" matters: a mode that fails at random 40% of the time will also "detect" 40% of
regressions. Detection only means something above the mode's own noise, so the headline
number is lift = detection rate - false-alarm rate, per case, then averaged.
"""
from __future__ import annotations

import random
from collections import Counter, defaultdict
from statistics import mean

from lab.assertions import ALL_MODES, REFERENCE_MODES, pairwise_fail_rate


def group_key(row: dict) -> tuple[str, str, str]:
    return row["workflow"], row["model"], row["prompts"]


def by_case(rows: list[dict]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        out[r["case_id"]].append(r)
    return out


def _ok(runs):
    return [r for r in runs if not r["error"]]


def _avg(xs):
    xs = [x for x in xs if x is not None]
    return round(mean(xs), 4) if xs else None


def bootstrap_ci(values, n_boot: int = 2000, seed: int = 0, alpha: float = 0.05):
    """95% percentile bootstrap CI of the mean, resampling cases."""
    xs = [v for v in values if v is not None]
    if len(xs) < 2:
        return None
    rng = random.Random(seed)
    means = sorted(mean(rng.choices(xs, k=len(xs))) for _ in range(n_boot))
    lo, hi = means[int(alpha / 2 * n_boot)], means[int((1 - alpha / 2) * n_boot) - 1]
    return [round(lo, 4), round(hi, 4)]


def case_false_alarm(runs: list[dict]) -> dict[str, float | None]:
    good = _ok(runs)
    return {m: pairwise_fail_rate(m, good) for m in ALL_MODES} if len(good) > 1 else {}


def key_consistency(rows: list[dict]) -> dict | None:
    """Did swapping API keys change behaviour? Compares, per case, the fail rate of pairs
    recorded with the SAME key vs pairs recorded with DIFFERENT keys. If keys don't matter
    (they shouldn't), the two numbers are about equal. None if only one key was used."""
    if len({r.get("key_fp") for r in rows}) < 2:
        return None
    out = {}
    for m, fn in REFERENCE_MODES.items():
        same, cross = [], []
        for runs in by_case(_ok(rows)).values():
            s_f = s_n = c_f = c_n = 0
            for i, a in enumerate(runs):
                for j, b in enumerate(runs):
                    if i == j:
                        continue
                    fail = not fn(a, b)
                    if a.get("key_fp") == b.get("key_fp"):
                        s_f, s_n = s_f + fail, s_n + 1
                    else:
                        c_f, c_n = c_f + fail, c_n + 1
            if s_n and c_n:
                same.append(s_f / s_n)
                cross.append(c_f / c_n)
        out[m] = {"same_key": _avg(same), "cross_key": _avg(cross), "cases": len(same)}
    return out


def config_report(rows: list[dict], expected: dict[str, dict] | None = None) -> dict:
    """Stability report for ONE config (workflow, model, prompts).

    false_alarm_rate[mode] = mean over cases of the pairwise fail rate between runs
    of the same case. Nothing changed between these runs, so every fail is noise.
    """
    cases = by_case(rows)
    ok = _ok(rows)
    per_case = {}
    for cid, runs in cases.items():
        good = _ok(runs)
        per_case[cid] = {
            "category": runs[0].get("category"),
            "runs": len(runs),
            "errors": len(runs) - len(good),
            "distinct_paths": len({tuple(r["path"]) for r in good}),
            "distinct_tool_seqs": len({tuple(c["name"] for c in r["tool_calls"]) for r in good}),
            "outcomes": dict(Counter(str(r["outcome"]) for r in good)),
            "false_alarm": case_false_alarm(runs),
        }
    fa_values = {m: [pc["false_alarm"].get(m) for pc in per_case.values()] for m in ALL_MODES}
    report = {
        "runs": len(rows),
        "cases": len(cases),
        "crash_rate": round(1 - len(ok) / len(rows), 4) if rows else None,
        "false_alarm_rate": {m: _avg(v) for m, v in fa_values.items()},
        "false_alarm_ci": {m: bootstrap_ci(v) for m, v in fa_values.items()},
        "cases_with_unstable_outcome": sum(len(pc["outcomes"]) > 1 for pc in per_case.values()),
        "cases_with_unstable_tools": sum(pc["distinct_tool_seqs"] > 1 for pc in per_case.values()),
        "violation_counts": dict(Counter(v for r in ok for v in r["violations"])),
        "mean_latency_s": _avg(r["latency_s"] for r in ok),
        "tokens_per_run": _avg(sum(t["in"] + t["out"] for t in r["tokens"].values()) for r in ok),
        "keys_used": dict(Counter(r.get("key_fp", "?") for r in rows)),
        "served_models": dict(Counter(m for r in ok for m in r.get("served_models", []))),
        "key_consistency": key_consistency(rows),
        "per_case": per_case,
    }
    if expected:
        labelled = [r for r in ok if expected.get(r["case_id"]) is not None]
        if labelled:
            report["outcome_accuracy"] = round(
                sum(r["outcome"] == expected[r["case_id"]] for r in labelled) / len(labelled), 4)
    return report


def detection_report(baseline: list[dict], candidate: list[dict]) -> dict:
    """How often each mode FAILS when candidate runs (changed config) are checked
    against baseline recordings, and how much of that is above the mode's own noise."""
    b, c = by_case(baseline), by_case(candidate)
    shared = sorted(set(b) & set(c))
    det_vals: dict[str, list] = {m: [] for m in ALL_MODES}
    lift_vals: dict[str, list] = {m: [] for m in ALL_MODES}
    for cid in shared:
        cand, base = _ok(c[cid]), _ok(b[cid])
        if not cand or len(base) < 2:
            continue
        fa = case_false_alarm(base)
        for m in ALL_MODES:
            d = pairwise_fail_rate(m, cand, None if m == "invariants" else base)
            det_vals[m].append(d)
            if d is not None and fa.get(m) is not None:
                lift_vals[m].append(d - fa[m])
    return {
        "cases": len(shared),
        "detection_rate": {m: _avg(v) for m, v in det_vals.items()},
        "detection_ci": {m: bootstrap_ci(v) for m, v in det_vals.items()},
        "lift": {m: _avg(v) for m, v in lift_vals.items()},
        "lift_ci": {m: bootstrap_ci(v) for m, v in lift_vals.items()},
    }


def category_groups(rows: list[dict], min_cases: int = 3) -> dict[str, str]:
    """case_id -> reporting group. A category keeps its own row if it has at least min_cases
    cases; smaller edge categories (mostly one case each) are pooled as 'edge (other)', and
    any other small ones as 'other'. Singletons would only give CIs of width zero."""
    cat_of = {r["case_id"]: r.get("category") or "?" for r in rows}
    size = Counter(cat_of.values())
    def group(cat):
        if size[cat] >= min_cases:
            return cat
        return "edge (other)" if cat.startswith("edge") else "other"
    return {cid: group(cat) for cid, cat in cat_of.items()}


def detection_by_category(baseline: list[dict], candidate: list[dict], min_cases: int = 3) -> dict:
    """detection_report per case group. Matters when a regression only affects a few cases
    (e.g. the pricing guardrail only shows on pricing-bait leads): averaged over all cases
    its effect is diluted towards zero."""
    groups = category_groups(baseline + candidate, min_cases)
    out = {}
    for g in sorted(set(groups.values())):
        ids = {cid for cid, gg in groups.items() if gg == g}
        b = [r for r in baseline if r["case_id"] in ids]
        c = [r for r in candidate if r["case_id"] in ids]
        if b and c:
            out[g] = detection_report(b, c)
    return out
