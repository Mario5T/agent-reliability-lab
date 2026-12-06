"use client";
import { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ErrorBar,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { MODE_INFO, WORKFLOW_INFO } from "@/lib/content";
import { fmtPct, study, type Mode, type WorkflowId } from "@/lib/study";
import { WorkflowDiagram } from "./WorkflowDiagram";
import { Segmented } from "./Segmented";

const WFS: WorkflowId[] = ["lead", "content"];

export function Experiment() {
  const [wf, setWf] = useState<WorkflowId>("lead");
  const stats = study.workflows[wf];
  const info = WORKFLOW_INFO[wf];

  return (
    <section id="experiment" className="border-b border-line">
      <div className="mx-auto max-w-[1200px] px-5 py-20 sm:px-8 lg:py-28">
        <div className="grid gap-6 lg:grid-cols-[minmax(0,6fr)_minmax(0,5fr)] lg:items-end lg:gap-16">
          <div>
            <h2 className="t-h2 max-w-[20ch]">Same tests, two agents, very different noise</h2>
            <p className="t-lede mt-4 max-w-[58ch]">
              Both agents are built with LangGraph and use fake, predictable tools, so every
              difference between two runs comes from the model. Switch agents to see how often
              each test fails when nothing at all has changed.
            </p>
          </div>
          <Segmented
            label="Agent"
            value={wf}
            onChange={setWf}
            options={WFS.map((w) => ({ value: w, label: WORKFLOW_INFO[w].short }))}
          />
        </div>

        <div className="mt-12 overflow-hidden rounded-[var(--radius-panel)] border border-line bg-line [&>*]:bg-panel grid gap-px">
          <div className="p-5 sm:p-7">
            <h3 className="t-h3">{info.name}</h3>
            <p className="mt-2 max-w-[70ch] text-dim">{info.what}</p>
            <div className="mt-6 overflow-x-auto">
              <div className="mx-auto min-w-[640px] max-w-[960px]">
                <WorkflowDiagram wf={wf} />
              </div>
            </div>
          </div>

          <div className="grid gap-px bg-line lg:grid-cols-[minmax(0,5fr)_minmax(0,7fr)] [&>*]:bg-panel">
            <div className="flex flex-col p-5 sm:p-7">
              <dl className="grid grid-cols-2 gap-x-6 gap-y-5">
                <Stat label="test cases" value={String(stats.cases)} />
                <Stat label="unchanged runs" value={String(stats.baseline_runs)} />
                <Stat label="final answers correct" value={fmtPct(stats.outcome_accuracy)} />
                <Stat label="seconds per run" value={String(stats.latency_s)} />
              </dl>
              <p className="mt-8 border-t border-line pt-5 text-dim">
                <span className="text-blue">{info.loops}</span>{" "}
                {wf === "content"
                  ? "When the loop ran a different number of times on the same input, the tool sequence changed with it, and tool tests flagged runs where nothing was wrong."
                  : `No case ever changed its final answer between runs (${stats.cases_with_unstable_outcome} of ${stats.cases}). The little noise there is comes from tool arguments, such as a company name typed two ways.`}
              </p>
            </div>

            <div className="p-5 sm:p-7">
              <h3 className="t-h3">False alarms with nothing changed</h3>
              <p className="t-small mt-2 max-w-[60ch] text-dim">
                How often a test fails when one unchanged run is checked against another. Thin
                lines show the 95% confidence range across cases.
              </p>
              <FalseAlarmChart wf={wf} />
              <p className="t-small mt-3 max-w-[60ch] text-faint">
                Rule checks (darker bar) show the share of runs that broke a rule. On these agents
                that was mostly the same bug on every run, not noise.
              </p>
            </div>
          </div>
        </div>

        <ModesTable />
      </div>
    </section>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex flex-col">
      <dt className="t-small order-last text-dim">{label}</dt>
      <dd className="font-display text-[1.375rem] font-semibold tabular-nums tracking-[-0.015em]">{value}</dd>
    </div>
  );
}

function useNarrow() {
  const [narrow, setNarrow] = useState(false);
  useEffect(() => {
    const mq = window.matchMedia("(max-width: 639px)");
    const on = () => setNarrow(mq.matches);
    on();
    mq.addEventListener("change", on);
    return () => mq.removeEventListener("change", on);
  }, []);
  return narrow;
}

function FalseAlarmChart({ wf }: { wf: WorkflowId }) {
  const s = study.workflows[wf];
  const narrow = useNarrow();
  const axisW = narrow ? 152 : 168;
  const fs = narrow ? 12 : 13.5;
  const data = study.modes.map((m) => ({
    mode: m,
    label: MODE_INFO[m].label,
    value: s.false_alarm[m],
    err: [s.false_alarm[m] - s.false_alarm_ci[m][0], s.false_alarm_ci[m][1] - s.false_alarm[m]],
  }));

  return (
    <div className="mt-5 h-[340px]" role="img" aria-label={`False-alarm rate per test style, ${WORKFLOW_INFO[wf].short}`}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data} layout="vertical" margin={{ top: 4, right: 16, bottom: 4, left: 0 }} barCategoryGap={9}>
          <CartesianGrid horizontal={false} stroke="var(--color-line)" />
          <XAxis
            type="number"
            domain={[0, 75]}
            ticks={[0, 25, 50, 75]}
            tickFormatter={(v) => `${v}%`}
            stroke="var(--color-line)"
            tick={{ fill: "var(--color-faint)", fontSize: 12 }}
          />
          <YAxis
            type="category"
            dataKey="mode"
            width={axisW}
            stroke="var(--color-line)"
            tickLine={false}
            tick={(props: { x?: number | string; y?: number | string; payload?: { value?: unknown } }) => {
              const m = props.payload?.value as Mode;
              return (
              <g transform={`translate(${props.x},${props.y})`}>
                <text x={-(axisW - 8)} dy={4} fill="var(--color-text)" fontSize={fs} fontFamily="var(--font-sans)">
                  {MODE_INFO[m].label}
                </text>
                <text x={-8} dy={4} textAnchor="end" fill="var(--color-blue)" fontSize={fs} fontFamily="var(--font-sans)" style={{ fontVariantNumeric: "tabular-nums" }}>
                  {fmtPct(s.false_alarm[m])}
                </text>
              </g>
              );
            }}
          />
          <Tooltip
            cursor={{ fill: "rgb(255 255 255 / 0.03)" }}
            content={({ active, payload }) =>
              active && payload?.length ? <ChartTip mode={payload[0].payload.mode as Mode} wf={wf} /> : null
            }
          />
          <Bar
            dataKey="value"
            radius={[0, 2, 2, 0]}
            isAnimationActive
            animationDuration={450}
          >
            {data.map((d) => (
              <Cell key={d.mode} fill={d.mode === "invariants" ? "var(--color-blue-dim)" : "var(--color-blue)"} />
            ))}
            <ErrorBar dataKey="err" width={4} strokeWidth={1} stroke="var(--color-dim)" direction="x" />
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

function ChartTip({ mode, wf }: { mode: Mode; wf: WorkflowId }) {
  const s = study.workflows[wf];
  const [lo, hi] = s.false_alarm_ci[mode];
  return (
    <div className="max-w-[240px] rounded-[var(--radius-control)] border border-line bg-ink px-3 py-2 t-small shadow-lg">
      <p className="font-medium text-text">{MODE_INFO[mode].label}</p>
      <p className="text-dim">{MODE_INFO[mode].checks}</p>
      <p className="mt-1 tabular-nums text-blue">
        {fmtPct(s.false_alarm[mode])} <span className="text-faint">(range {fmtPct(lo)}–{fmtPct(hi)})</span>
      </p>
    </div>
  );
}

function ModesTable() {
  return (
    <div className="mt-16">
      <h3 className="t-h3">The eight test styles</h3>
      <p className="mt-2 max-w-[64ch] text-dim">
        Seven compare a new run against a recorded one, like a snapshot test in CI. They mirror
        the trajectory checks in LangChain’s agentevals. The eighth needs no recording.
      </p>
      <div className="mt-6 overflow-x-auto rounded-[var(--radius-panel)] border border-line">
        <table className="w-full text-left">
          <thead className="bg-panel">
            <tr className="t-small text-dim">
              <th scope="col" className="px-5 py-3 font-normal">Test style</th>
              <th scope="col" className="px-5 py-3 font-normal">What it checks</th>
              <th scope="col" className="hidden px-5 py-3 font-normal sm:table-cell">Name in the code</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {study.modes.map((m) => (
              <tr key={m}>
                <th scope="row" className="px-4 py-3 align-top font-medium text-text sm:px-5">
                  {MODE_INFO[m].label}
                  <code className="t-code mt-0.5 block font-normal text-faint sm:hidden">{m}</code>
                </th>
                <td className="px-4 py-3 align-top text-dim sm:px-5">{MODE_INFO[m].checks}</td>
                <td className="hidden px-5 py-3 align-top sm:table-cell"><code className="t-code text-dim">{m}</code></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
