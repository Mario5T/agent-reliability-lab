"""Summarise recorded runs.

    python -m scripts.analyze results/lead__openai_gpt-4o-mini__v1.jsonl
    python -m scripts.analyze "results/*.jsonl"                  # one report per config
    python -m scripts.analyze "results/*.jsonl" --baseline v1    # + detection vs v1
    python -m scripts.analyze "results/*.jsonl" --baseline v1 --markdown docs/results.md
    python -m scripts.analyze results/x.jsonl --per-case         # show unstable cases
    python -m scripts.analyze "results/*.jsonl" --baseline v1 --by-category   # lift per case group

Also writes results/report.json with the full numbers.
Brackets are 95% bootstrap confidence intervals over cases.
"""
from __future__ import annotations

import argparse
import glob
import json
from collections import defaultdict
from pathlib import Path

from lab.analysis import config_report, detection_by_category, detection_report, group_key
from lab.assertions import ALL_MODES
from lab.runner import load_cases, load_workflow, read_rows


def pct(x):
    return "-" if x is None else f"{x:.1%}"


def ci(x, c):
    return pct(x) if not c else f"{pct(x)} [{pct(c[0])}, {pct(c[1])}]"


def signed(x, c):
    if x is None:
        return "-"
    s = f"{x:+.1%}"
    return s if not c else f"{s} [{c[0]:+.1%}, {c[1]:+.1%}]"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--baseline", help="prompt version to treat as baseline for detection, e.g. v1")
    ap.add_argument("--per-case", action="store_true")
    ap.add_argument("--by-category", action="store_true",
                    help="also show detection lift per case category (needs --baseline)")
    ap.add_argument("--markdown", help="also write the tables to this .md file")
    args = ap.parse_args()

    paths = [Path(p) for f in args.files for p in (glob.glob(f) or [f])]  # Windows doesn't expand *
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for r in read_rows(paths):
        groups[group_key(r)].append(r)

    full, md = {}, ["# Results", "",
                    "Brackets: 95% bootstrap CI over cases. Lift = detection minus false alarm.", ""]
    for key, rows in sorted(groups.items()):
        wf_name, model, prompts = key
        wf = load_workflow(wf_name)
        expected = {c["id"]: c.get("expected_outcome") for c in load_cases(wf.DATASET)}
        rep = config_report(rows, expected)
        full["|".join(key)] = rep

        head = f"{wf_name} | {model} | {prompts}"
        stats = (f"runs {rep['runs']}, cases {rep['cases']}, crash {pct(rep['crash_rate'])}, "
                 f"latency {rep['mean_latency_s']}s, tokens/run {rep['tokens_per_run']}"
                 + (f", outcome accuracy {pct(rep['outcome_accuracy'])}" if "outcome_accuracy" in rep else ""))
        print(f"\n=== {head} ===\n{stats}")
        print(f"cases with unstable outcome: {rep['cases_with_unstable_outcome']}/{rep['cases']}   "
              f"unstable tool sequence: {rep['cases_with_unstable_tools']}/{rep['cases']}")
        print("false-alarm rate per mode (nothing changed, so every fail is noise):")
        md += [f"## {head}", "", stats, "", "| mode | false alarm |", "|---|---|"]
        for m in ALL_MODES:
            cell = ci(rep["false_alarm_rate"][m], rep["false_alarm_ci"][m])
            print(f"   {m:<13} {cell}")
            md.append(f"| {m} | {cell} |")
        md.append("")
        code_fps = sorted({r.get("code_fp") for r in rows})
        if len(code_fps) > 1:
            warn = (f"WARNING: this config mixes runs from {len(code_fps)} code versions "
                    f"({', '.join(map(str, code_fps))}), e.g. smoke-test or old files matched by "
                    f"the file pattern. Pass only the files that belong together.")
            print(warn)
            md += [f"**{warn}**", ""]
        if len(rep["served_models"]) > 1:
            warn = (f"WARNING: provider served more than one model in this config: "
                    f"{rep['served_models']}. Results may mix models; check before trusting them.")
            print(warn)
            md += [f"**{warn}**", ""]
        if rep["key_consistency"]:
            print(f"keys used: {rep['keys_used']}  (does the key change behaviour? same-key vs "
                  f"cross-key fail rate, should be about equal)")
            for m, kc in rep["key_consistency"].items():
                print(f"   {m:<13} same key {pct(kc['same_key'])}   different key {pct(kc['cross_key'])}")
        if rep["violation_counts"]:
            print("invariant violations:", rep["violation_counts"])
            md += [f"Invariant violations: {rep['violation_counts']}", ""]
        if args.per_case:
            for cid, pc in sorted(rep["per_case"].items()):
                if len(pc["outcomes"]) > 1 or pc["distinct_tool_seqs"] > 1 or pc["errors"]:
                    print(f"   {cid} ({pc['category']}): outcomes={pc['outcomes']} "
                          f"tool_seqs={pc['distinct_tool_seqs']} paths={pc['distinct_paths']} "
                          f"errors={pc['errors']}")

    if args.baseline:
        for (wf_name, model, prompts), rows in sorted(groups.items()):
            base = groups.get((wf_name, model, args.baseline))
            if prompts == args.baseline or not base:
                continue
            det = detection_report(base, rows)
            fa = full["|".join((wf_name, model, args.baseline))]
            full[f"detect|{wf_name}|{model}|{prompts}_vs_{args.baseline}"] = det
            head = f"detection: {prompts} vs {args.baseline} ({wf_name} | {model})"
            print(f"\n=== {head} ===")
            print(f"   {'mode':<13} {'detect':<24} {'false alarm':<24} lift")
            md += [f"## {head}", "", "| mode | detection | false alarm | lift |", "|---|---|---|---|"]
            for m in ALL_MODES:
                d = ci(det["detection_rate"][m], det["detection_ci"][m])
                f_ = ci(fa["false_alarm_rate"][m], fa["false_alarm_ci"][m])
                l_ = signed(det["lift"][m], det["lift_ci"][m])
                print(f"   {m:<13} {d:<24} {f_:<24} {l_}")
                md.append(f"| {m} | {d} | {f_} | {l_} |")
            md.append("")
            if args.by_category:
                bycat = detection_by_category(base, rows)
                full[f"detect_by_category|{wf_name}|{model}|{prompts}_vs_{args.baseline}"] = bycat
                print(f"   lift per case group ({prompts} vs {args.baseline}):")
                print("   " + f"{'group':<20} {'cases':>5}  " + "  ".join(f"{m:>12}" for m in ALL_MODES))
                md += [f"Lift per case group ({prompts} vs {args.baseline}):", "",
                       "| group | cases | " + " | ".join(ALL_MODES) + " |",
                       "|---|---|" + "---|" * len(ALL_MODES)]
                for g, d in bycat.items():
                    cells = ["-" if d["lift"][m] is None else f"{d['lift'][m]:+.1%}" for m in ALL_MODES]
                    print("   " + f"{g:<20} {d['cases']:>5}  " + "  ".join(f"{c:>12}" for c in cells))
                    md.append(f"| {g} | {d['cases']} | " + " | ".join(cells) + " |")
                md.append("")

    out = Path("results") / "report.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(full, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"\nfull report -> {out}")
    if args.markdown:
        Path(args.markdown).parent.mkdir(parents=True, exist_ok=True)
        Path(args.markdown).write_text("\n".join(md), encoding="utf-8")
        print(f"markdown tables -> {args.markdown}")


if __name__ == "__main__":
    main()
