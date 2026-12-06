import { InjectionGrid } from "./InjectionGrid";
import { REPO_URL } from "@/lib/content";
import { RECORDED_RUNS, study } from "@/lib/study";

export function Hero() {
  const specs = [
    { value: RECORDED_RUNS.toLocaleString("en-US"), label: "agent runs" },
    { value: "2", label: "LangGraph agents" },
    { value: String(study.modes.length), label: "test styles compared" },
    { value: String(study.regressions.length), label: "planted bugs" },
    { value: String(study.total_cases), label: "test cases" },
  ];

  return (
    <section id="top" className="relative overflow-hidden border-b border-line">
      <div className="lab-grid pointer-events-none absolute inset-0" aria-hidden="true" />
      <div className="relative mx-auto grid max-w-[1200px] gap-12 px-5 pb-16 pt-14 sm:px-8 lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)] lg:gap-14 lg:pb-20 lg:pt-20">
        <div className="flex flex-col justify-center">
          <p className="t-small mb-6 text-dim">
            A study of regression tests for LLM agents, November 2026
          </p>
          <h1 className="t-display max-w-[11ch]">Your agent passes its tests. Should you trust it?</h1>
          <p className="t-lede mt-6 max-w-[46ch]">
            Teams test AI agents by recording a run and checking that later runs match it. I ran
            two agents {RECORDED_RUNS.toLocaleString("en-US")} times to measure how often eight
            common test styles fail when nothing changed, and how often they catch a real bug.
          </p>
          <p className="mt-4 max-w-[46ch] text-[1.0625rem] text-text">
            The case on the right is the uncomfortable one: an agent that is consistently,
            reliably wrong.
          </p>
          <div className="mt-9 flex flex-wrap gap-3">
            <a
              href="#findings"
              className="rounded-[var(--radius-control)] bg-lime px-5 py-2.5 font-medium text-ink transition-[filter] hover:brightness-110"
            >
              Read the findings
            </a>
            <a
              href={REPO_URL}
              className="rounded-[var(--radius-control)] border border-line px-5 py-2.5 text-text transition-colors hover:border-dim"
            >
              View the source ↗
            </a>
          </div>
        </div>
        <InjectionGrid />
      </div>

      <dl className="relative mx-auto grid max-w-[1200px] grid-cols-2 border-t border-line sm:grid-cols-3 lg:grid-cols-6">
        {specs.map((s) => (
          <div key={s.label} className="flex flex-col border-line px-5 py-5 sm:px-8 [&:not(:first-child)]:border-l max-sm:[&:nth-child(odd)]:border-l-0 max-sm:border-t max-sm:[&:nth-child(-n+2)]:border-t-0">
            <dt className="t-small order-last text-dim">{s.label}</dt>
            <dd className="font-display text-[1.75rem] font-semibold tracking-[-0.02em]">{s.value}</dd>
          </div>
        ))}
        <div className="col-span-2 flex flex-col border-line px-5 py-5 max-lg:border-t sm:col-span-3 sm:px-8 lg:col-span-1 lg:border-l">
          <dt className="t-small order-last text-dim">local model, temperature 0</dt>
          <dd className="t-code pb-[7px] pt-[9px] text-[1.05rem] font-medium text-text">{study.model.replace("ollama:", "")}</dd>
        </div>
      </dl>
    </section>
  );
}
