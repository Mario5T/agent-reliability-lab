import { FINDINGS, MODE_INFO, REGRESSION_INFO, WORKFLOW_INFO } from "@/lib/content";
import { fmtPct, fmtPts, study, type Mode } from "@/lib/study";

const REF_MODES = study.modes.filter((m) => m !== "invariants");

export function Findings() {
  return (
    <section id="findings" className="border-b border-line">
      <div className="mx-auto max-w-[1200px] px-5 py-20 sm:px-8 lg:py-28">
        <h2 className="t-h2 max-w-[22ch]">What 1,500 runs showed</h2>
        <p className="t-lede mt-4 max-w-[60ch]">
          Three results stand out. Each holds for one model and two agents, so read them as
          strong hints for your own setup, not as rules.
        </p>

        <div className="mt-14 divide-y divide-line border-t border-line">
          <Finding i={0} visual={<NoiseRanges />} />
          <Finding i={1} visual={<DroppedTool />} />
          <Finding i={2} visual={<BugVerdicts />} />
        </div>
      </div>
    </section>
  );
}

function Finding({ i, visual }: { i: number; visual: React.ReactNode }) {
  const f = FINDINGS[i];
  return (
    <article className="grid gap-8 py-10 lg:grid-cols-[minmax(0,6fr)_minmax(0,5fr)] lg:gap-16 lg:py-12">
      <div>
        <h3 className="font-display text-[1.6rem] font-semibold leading-[1.15] tracking-[-0.02em] sm:text-[1.9rem]">
          {f.claim}
        </h3>
        <p className="mt-4 max-w-[58ch] text-dim">{f.body}</p>
      </div>
      <div className="self-center">{visual}</div>
    </article>
  );
}

/** Finding 1: range of false-alarm rates across the 7 reference tests, per agent. */
function NoiseRanges() {
  const max = 40;
  const rows = (["lead", "content"] as const).map((wf) => {
    const v = REF_MODES.map((m) => study.workflows[wf].false_alarm[m]);
    return { wf, lo: Math.min(...v), hi: Math.max(...v) };
  });
  return (
    <figure aria-label="False-alarm range per agent">
      <p className="t-small mb-4 text-dim">
        False alarms with nothing changed, lowest to highest across the 7 recorded-run tests
      </p>
      <div className="space-y-5">
        {rows.map((r) => (
          <div key={r.wf}>
            <div className="mb-1.5 flex justify-between t-small">
              <span className="text-text">{WORKFLOW_INFO[r.wf].short}</span>
              <span className="tabular-nums text-blue">
                {fmtPct(r.lo)} – {fmtPct(r.hi)}
              </span>
            </div>
            <div className="relative h-3 rounded-full bg-raised">
              <div
                className="absolute inset-y-0 rounded-full bg-blue"
                style={{
                  left: `${(r.lo / max) * 100}%`,
                  width: `max(6px, ${((r.hi - r.lo) / max) * 100}%)`,
                }}
              />
            </div>
          </div>
        ))}
        <div className="flex justify-between t-small text-faint tabular-nums" aria-hidden="true">
          <span>0%</span>
          <span>20%</span>
          <span>40%</span>
        </div>
      </div>
    </figure>
  );
}

/** Finding 2: lift on the dropped-tool bug for a few contrasting tests. */
function DroppedTool() {
  const reg = study.regressions.find((r) => r.id === "v3_skip_news")!;
  const show: Mode[] = ["strict", "superset", "subset", "node_path", "outcome_only"];
  return (
    <figure aria-label="Lift on the dropped-tool bug">
      <p className="t-small mb-4 text-dim">
        Points caught above each test’s own noise, when the agent dropped a tool
      </p>
      <div className="space-y-2.5">
        {show.map((m) => {
          const v = reg.lift[m];
          return (
            <div key={m} className="grid grid-cols-[8.5rem_1fr_3.25rem] items-center gap-3 t-small">
              <span className="text-text">{MODE_INFO[m].label}</span>
              <div className="h-3 rounded-[2px] bg-raised">
                <div className="h-full rounded-[2px] bg-lime" style={{ width: `${Math.max(v, 0)}%` }} />
              </div>
              <span className={`text-right tabular-nums ${v > 1 ? "text-lime" : "text-dim"}`}>{fmtPts(v)}</span>
            </div>
          );
        })}
      </div>
    </figure>
  );
}

/** Finding 3: did each planted bug do what its name says? */
function BugVerdicts() {
  const tone = { yes: "text-lime", partly: "text-blue", no: "text-rust" } as const;
  const word = { yes: "Yes", partly: "Partly", no: "No" } as const;
  return (
    <figure aria-label="Did each planted bug happen as named">
      <p className="t-small mb-4 text-dim">Did the planted bug do what its name says?</p>
      <ul className="divide-y divide-line border-y border-line">
        {study.regressions.map((r) => {
          const info = REGRESSION_INFO[r.id];
          return (
            <li key={r.id} className="grid grid-cols-[1fr_auto] gap-4 py-2.5 t-small">
              <span className="text-text">
                {info.title}
                <span className="ml-2 text-faint">{WORKFLOW_INFO[r.workflow].short.toLowerCase()}</span>
              </span>
              <span className={`font-medium ${tone[info.happened]}`}>{word[info.happened]}</span>
            </li>
          );
        })}
      </ul>
    </figure>
  );
}
