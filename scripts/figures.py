"""Draw the write-up's figures from results/report.json (written by scripts/analyze).

    python -m scripts.figures                               # -> docs/figures/
    python -m scripts.figures --out docs/figures/pilot --md docs/results_x_pilot.md

Writes plain SVG files (no plotting library needed; they open in any browser and render
on GitHub). Hovering a dot or cell shows its exact value. With --md, appends a Figures
section linking them to that markdown report.

  false_alarm.svg          false-alarm rate per assertion mode, one panel per workflow
  lift.svg                 detection lift per mode (+95% CI), one panel per regression
  lift_by_group_<wf>.svg   lift per case group x mode (heatmap), one per workflow
"""
from __future__ import annotations

import argparse
import json
from html import escape
from pathlib import Path

from lab.assertions import ALL_MODES

# Reference palette (light surface). One series per panel, so one hue.
SURFACE, INK, INK2 = "#ffffff", "#191919", "#666666"
GRID, AXIS, SERIES = "#e7e7e7", "#c2c2c2", "#257de0"
POS_POLE, NEG_POLE, MID = (0x17, 0x57, 0xac), (0xec, 0x46, 0x47), (0xef, 0xef, 0xef)  # blue <-> red
FONT = 'system-ui, -apple-system, "Segoe UI", sans-serif'

ROW_H, LABEL_W, PANEL_W, GAP, TOP = 26, 104, 300, 64, 58


def pct(x):
    return "-" if x is None else f"{x:.0%}"


def spct(x):
    if x is None:
        return "-"
    return "0%" if round(x, 2) == 0 else f"{x:+.0%}"


def _svg(w, h, body, title, subtitle):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" '
            f'font-family=\'{FONT}\' role="img" aria-label="{escape(title)}">'
            f'<rect width="{w}" height="{h}" fill="{SURFACE}"/>'
            f'<text x="16" y="24" font-size="15" font-weight="600" fill="{INK}">{escape(title)}</text>'
            f'<text x="16" y="42" font-size="12" fill="{INK2}">{escape(subtitle)}</text>'
            + "".join(body) + "</svg>")


def dot_panels(panels, lo, hi, ticks, fmt, title, subtitle, zero_line=False):
    """panels: list of (panel_title, {mode: (value, [ci_lo, ci_hi] | None)})."""
    n = len(panels)
    w = 16 + LABEL_W + n * PANEL_W + (n - 1) * GAP + 36
    plot_h = ROW_H * len(ALL_MODES)
    h = TOP + 22 + plot_h + 34
    body = []
    y0 = TOP + 22
    for m_i, m in enumerate(ALL_MODES):                      # row labels (shared)
        cy = y0 + m_i * ROW_H + ROW_H / 2
        body.append(f'<text x="{16 + LABEL_W - 10}" y="{cy + 4}" font-size="12" fill="{INK}" '
                    f'text-anchor="end">{m}</text>')
    for p_i, (ptitle, vals) in enumerate(panels):
        x0 = 16 + LABEL_W + p_i * (PANEL_W + GAP)
        sx = lambda v: x0 + (v - lo) / (hi - lo) * PANEL_W
        body.append(f'<text x="{x0}" y="{TOP + 10}" font-size="12" font-weight="600" fill="{INK}">'
                    f'{escape(ptitle)}</text>')
        for t in ticks:                                       # recessive grid + tick labels
            body.append(f'<line x1="{sx(t)}" x2="{sx(t)}" y1="{y0}" y2="{y0 + plot_h}" '
                        f'stroke="{AXIS if (zero_line and t == 0) else GRID}" stroke-width="1"/>')
            body.append(f'<text x="{sx(t)}" y="{y0 + plot_h + 16}" font-size="11" fill="{INK2}" '
                        f'text-anchor="middle" style="font-variant-numeric: tabular-nums">{fmt(t)}</text>')
        for m_i, m in enumerate(ALL_MODES):
            cy = y0 + m_i * ROW_H + ROW_H / 2
            v, ci = vals.get(m, (None, None))
            if v is None:
                body.append(f'<text x="{x0 + 4}" y="{cy + 4}" font-size="11" fill="{INK2}">no data</text>')
                continue
            tip = f"{m}: {fmt(v)}" + (f" (95% CI {fmt(ci[0])} to {fmt(ci[1])})" if ci else "")
            if ci:
                body.append(f'<line x1="{sx(ci[0])}" x2="{sx(ci[1])}" y1="{cy}" y2="{cy}" stroke="{SERIES}" '
                            f'stroke-width="2" stroke-linecap="round" opacity="0.55"/>')
            body.append(f'<g><title>{escape(tip)}</title>'
                        f'<circle cx="{sx(v)}" cy="{cy}" r="10" fill="transparent"/>'     # hit target
                        f'<circle cx="{sx(v)}" cy="{cy}" r="4.5" fill="{SERIES}" stroke="{SURFACE}" '
                        f'stroke-width="2"/></g>')
    return _svg(w, h, body, title, subtitle)


def _mix(a, b, t):
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


def _cell_color(v):
    t = min(abs(v), 1.0)
    return _mix(MID, POS_POLE if v >= 0 else NEG_POLE, t)


def _ink_on(hexcol):
    r, g, b = (int(hexcol[i:i + 2], 16) / 255 for i in (1, 3, 5))
    lum = 0.2126 * r ** 2.2 + 0.7152 * g ** 2.2 + 0.0722 * b ** 2.2
    return INK if lum > 0.28 else "#ffffff"


def heatmap(sections, title, subtitle):
    """sections: list of (regression, [(group, n_cases, {mode: lift or None})]). Diverging:
    blue = caught above noise, gray = nothing beyond noise, red = fails LESS than its noise."""
    cw, ch, lw, hh = 80, 30, 150, 26
    n_rows = sum(len(r) for _, r in sections)
    w = 16 + lw + cw * len(ALL_MODES) + 16
    h = TOP + 34 + ch * n_rows + hh * len(sections) + 56
    body = []
    y0 = TOP + 34
    for j, m in enumerate(ALL_MODES):
        body.append(f'<text x="{16 + lw + j * cw + cw / 2}" y="{y0 - 10}" font-size="11" fill="{INK2}" '
                    f'text-anchor="middle">{m}</text>')
    y = y0
    rows = []
    for reg, grp_rows in sections:
        body.append(f'<text x="16" y="{y + hh - 8}" font-size="12" font-weight="600" fill="{INK}">'
                    f'{escape(reg)}</text>')
        y += hh
        for r in grp_rows:
            rows.append((y, r))
            y += ch
    for y, (label, n, vals) in rows:
        body.append(f'<text x="{16 + lw - 10}" y="{y + ch / 2 + 4}" font-size="12" fill="{INK}" '
                    f'text-anchor="end">{escape(label)} ({n})</text>')
        for j, m in enumerate(ALL_MODES):
            v = vals.get(m)
            x = 16 + lw + j * cw
            if v is None:
                body.append(f'<rect x="{x + 1}" y="{y + 1}" width="{cw - 2}" height="{ch - 2}" rx="4" '
                            f'fill="{SURFACE}" stroke="{GRID}"/>')
                continue
            col = _cell_color(v)
            body.append(f'<g><title>{escape(f"{label}, {m}: lift {spct(v)}")}</title>'
                        f'<rect x="{x + 1}" y="{y + 1}" width="{cw - 2}" height="{ch - 2}" rx="4" fill="{col}"/>'
                        f'<text x="{x + cw / 2}" y="{y + ch / 2 + 4}" font-size="11" fill="{_ink_on(col)}" '
                        f'text-anchor="middle" style="font-variant-numeric: tabular-nums">{spct(v)}</text></g>')
    ly = y + ch + 20
    body.append(f'<text x="16" y="{ly}" font-size="11" fill="{INK2}">(n) = cases in the group. '
                f'Blue: fails more than its own noise, so it caught the change. Gray: no better '
                f'than noise.</text>')
    body.append(f'<text x="16" y="{ly + 16}" font-size="11" fill="{INK2}">Red: fails less often '
                f'than its own noise (no detection). Hover a cell for its exact value.</text>')
    return _svg(w, h, body, title, subtitle)


def build(report: dict, out: Path) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    written = []
    configs = {k: v for k, v in report.items() if not k.startswith("detect")}
    baselines = sorted((k, v) for k, v in configs.items() if k.split("|")[2] == "v1")
    model = baselines[0][0].split("|")[1] if baselines else "?"

    if baselines:
        panels = [(f"{k.split('|')[0]} workflow ({v['cases']} cases, {v['runs']} runs)",
                   {m: (v["false_alarm_rate"].get(m), v["false_alarm_ci"].get(m)) for m in ALL_MODES})
                  for k, v in baselines]
        p = out / "false_alarm.svg"
        p.write_text(dot_panels(panels, 0, 1, [0, .25, .5, .75, 1], pct,
                                "How often each test fails when nothing changed",
                                f"False-alarm rate per assertion mode, baseline prompt (v1), {model}. "
                                f"Line = 95% CI over cases."), encoding="utf-8")
        written.append(p)

    dets = sorted((k, v) for k, v in report.items() if k.startswith("detect|"))
    if dets:
        panels = [(f"{k.split('|')[1]}: {k.split('|')[3].split('_vs_')[0]}",
                   {m: (v["lift"].get(m), v["lift_ci"].get(m)) for m in ALL_MODES}) for k, v in dets]
        rows_of = [panels[i:i + 2] for i in range(0, len(panels), 2)]
        parts = []
        for chunk in rows_of:      # at most 2 panels side by side, stacked vertically
            parts.append(dot_panels(chunk, -1, 1, [-1, -.5, 0, .5, 1], spct, "", "", zero_line=True))
        p = out / "lift.svg"
        p.write_text(_stack(parts, "How much each test catches beyond its own noise",
                            f"Lift = detection rate minus false-alarm rate, per seeded regression, {model}. "
                            f"Right of 0 = real signal. Line = 95% CI."), encoding="utf-8")
        written.append(p)

    for wf in sorted({k.split("|")[1] for k in report if k.startswith("detect_by_category|")}):
        sections = []
        for k, groups in sorted(report.items()):
            if not k.startswith(f"detect_by_category|{wf}|"):
                continue
            reg = k.split("|")[3].split("_vs_")[0]
            sections.append((f"Regression: {reg}",
                             [(g, d["cases"], d["lift"]) for g, d in groups.items()]))
        if sections:
            p = out / f"lift_by_group_{wf}.svg"
            p.write_text(heatmap(sections, f"{wf} workflow: lift per case group",
                                 f"Which regressions each mode catches, split by kind of case, {model}."),
                         encoding="utf-8")
            written.append(p)
    return written


def _stack(svgs: list[str], title: str, subtitle: str) -> str:
    """Stack panel-rows vertically under one title (each part drawn with an empty title)."""
    import re
    inner, y, w = [], 0, 0
    for s in svgs:
        pw, ph = (int(float(x)) for x in re.search(r'width="([\d.]+)" height="([\d.]+)"', s).groups())
        body = s[s.index(">") + 1: s.rindex("</svg>")]
        body = re.sub(r'<rect width="[\d.]+" height="[\d.]+" fill="[^"]+"/>', "", body, count=1)
        inner.append(f'<g transform="translate(0,{y})">{body}</g>')
        y += ph - 30
        w = max(w, pw)
    return _svg(w, y + 40, inner, title, subtitle)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--report", default="results/report.json")
    ap.add_argument("--out", default="docs/figures")
    ap.add_argument("--md", help="append a Figures section with links to this markdown file")
    args = ap.parse_args()
    report = json.loads(Path(args.report).read_text(encoding="utf-8"))
    files = build(report, Path(args.out))
    for f in files:
        print(f"figure -> {f}")
    if args.md and files:
        md = Path(args.md)
        import os
        lines = ["", "## Figures", ""] + [
            f"![{f.stem}]({Path(os.path.relpath(f, md.parent)).as_posix()})" for f in files]
        with md.open("a", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
