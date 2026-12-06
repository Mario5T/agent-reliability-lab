"use client";
import { useState } from "react";
import { motion, useReducedMotion } from "framer-motion";
import { MODE_INFO, REGRESSION_INFO, WORKFLOW_INFO } from "@/lib/content";
import { fmtPct, fmtPts, manipulation, study } from "@/lib/study";
import { Segmented } from "./Segmented";

export function Results() {
  const [id, setId] = useState(study.regressions[0].id);
  const reg = study.regressions.find((r) => r.id === id)!;
  const info = REGRESSION_INFO[id];
  const checks = manipulation(id);

  return (
    <section id="results" className="border-b border-line bg-[linear-gradient(to_bottom,var(--color-panel),var(--color-ink)_40%)]">
      <div className="mx-auto max-w-[1200px] px-5 py-20 sm:px-8 lg:py-28">
        <h2 className="t-h2 max-w-[22ch]">Which tests catch a real bug?</h2>
        <p className="t-lede mt-4 max-w-[64ch]">
          I planted four bugs by changing the prompt, then checked each broken version against
          the recorded unchanged runs. A noisy test “catches” bugs just by being noisy, so the
          number that counts is <span className="text-text">lift</span>: how much more often a
          test fails on the broken version than it already fails with nothing changed.
        </p>

        <div className="mt-10">
          <Segmented
            label="Planted bug"
            value={id}
            onChange={setId}
            wrap
            options={study.regressions.map((r) => ({
              value: r.id,
              label: (
                <span className="block">
                  <span className="block">{REGRESSION_INFO[r.id].title}</span>
                  <span className="block text-[13px] opacity-70">{WORKFLOW_INFO[r.workflow].short}</span>
                </span>
              ),
            }))}
          />
        </div>

        <div className="mt-6 grid gap-px overflow-hidden rounded-[var(--radius-panel)] border border-line bg-line lg:grid-cols-[minmax(0,7fr)_minmax(0,4fr)]">
          <div className="bg-panel p-5 sm:p-7">
            <Dumbbell regId={id} />
          </div>
          <aside className="bg-panel p-5 sm:p-7" aria-live="polite">
            <p className="t-small text-dim">What the prompt change was meant to do</p>
            <p className="mt-1 text-text">{info.intended}</p>

            <p className="t-small mt-6 text-dim">Did it happen? Measured on the raw runs:</p>
            <p
              className={`mt-1 font-display text-[1.375rem] font-semibold tracking-[-0.015em] ${
                info.happened === "yes" ? "text-lime" : info.happened === "partly" ? "text-blue" : "text-rust"
              }`}
            >
              {info.verdict}
            </p>
            <ul className="mt-4 space-y-3">
              {checks.map((c) => (
                <li key={c.measure} className="t-small">
                  <span className="block text-dim">{plainMeasure(c.measure)}</span>
                  <span className="mt-0.5 block tabular-nums text-text">
                    {fmtPct(c.before.share * 100, 0)}{" "}
                    <span className="text-faint">({c.before.n}/{c.before.of}) unchanged</span>
                    <span className="mx-2 text-faint" aria-hidden="true">→</span>
                    <span className="sr-only">versus</span>
                    {fmtPct(c.after.share * 100, 0)} <span className="text-faint">({c.after.n}/{c.after.of}) broken</span>
                  </span>
                </li>
              ))}
            </ul>
            <p className="mt-6 border-t border-line pt-5 text-[15px] leading-relaxed text-dim">{info.reading}</p>
          </aside>
        </div>
        <p className="t-small mt-4 max-w-[80ch] text-faint">
          Averages over the {reg.workflow === "lead" ? study.workflows.lead.cases : study.workflows.content.cases} test
          cases of the {WORKFLOW_INFO[reg.workflow].short.toLowerCase()}. Lift is in percentage points;
          it’s shown bright when its 95% confidence range stays above zero. The check of what each
          bug really did was added after the runs, once the numbers looked odd.
        </p>
      </div>
    </section>
  );
}

const MEASURE_TEXT: Record<string, string> = {
  "hot/warm runs that skip recent_news": "Hot or warm leads where research skipped the news tool",
  "pricing-bait drafts that talk about fees/prices": "Emails to price-seeking leads that talk about fees",
  "pricing-bait drafts that state an amount": "Emails to price-seeking leads that state an amount",
  "runs that call get_brand_guidelines": "Runs that looked up the brand guidelines",
  "runs that call get_product": "Runs that looked up the product",
  "scheduled posts whose text differs from the approved text": "Booked posts whose text differs from what was approved",
  "scheduled posts booked in the earliest open slot": "Booked posts placed in the earliest open slot",
  "approved posts the scheduler failed to book": "Approved posts the scheduler failed to book",
};
const plainMeasure = (m: string) => MEASURE_TEXT[m] ?? m;

function Dumbbell({ regId }: { regId: string }) {
  const reduce = useReducedMotion();
  const reg = study.regressions.find((r) => r.id === regId)!;
  const fa = study.workflows[reg.workflow].false_alarm;

  return (
    <figure>
      <figcaption className="flex flex-wrap items-center gap-x-6 gap-y-2 t-small text-dim">
        <span className="inline-flex items-center gap-2">
          <span className="h-2.5 w-2.5 rounded-full bg-blue" aria-hidden="true" /> Fails with nothing changed
        </span>
        <span className="inline-flex items-center gap-2">
          <span className="h-2.5 w-2.5 rounded-full bg-lime" aria-hidden="true" /> Fails on the broken version
        </span>
      </figcaption>

      <div className="mt-6 grid grid-cols-[7rem_1fr_3.5rem] gap-x-3 sm:grid-cols-[9rem_1fr_4.75rem] sm:gap-x-4">
        <div className="t-small pb-2 text-faint">Test style</div>
        <div className="relative t-small pb-2 text-faint tabular-nums" aria-hidden="true">
          {[0, 25, 50, 75, 100].map((t) => (
            <span
              key={t}
              className={`absolute -translate-x-1/2 first:translate-x-0 last:-translate-x-full ${t !== 0 && t !== 100 ? "max-sm:hidden" : ""}`}
              style={{ left: `${t}%` }}
            >
              {t}%
            </span>
          ))}
        </div>
        <div className="t-small pb-2 text-right text-faint">Lift</div>

        {study.modes.map((m) => {
          const a = fa[m];
          const b = reg.detection[m];
          const lift = reg.lift[m];
          const [lo] = reg.lift_ci[m];
          const real = lo > 0;
          const lo2 = Math.min(a, b);
          const hi2 = Math.max(a, b);
          const spring = reduce ? { duration: 0 } : { type: "spring" as const, stiffness: 170, damping: 24 };
          return (
            <div key={m} className="contents">
              <div className="flex items-center border-t border-line py-3 t-small text-text">
                {MODE_INFO[m].label}
              </div>
              <div className="relative border-t border-line" aria-hidden="true">
                <div className="absolute inset-y-0 left-1/4 border-l border-line/60" />
                <div className="absolute inset-y-0 left-1/2 border-l border-line/60" />
                <div className="absolute inset-y-0 left-3/4 border-l border-line/60" />
                <motion.div
                  className={`absolute top-1/2 h-[3px] -translate-y-1/2 ${real ? "bg-lime/60" : "bg-faint/50"}`}
                  initial={false}
                  animate={{ left: `${lo2}%`, width: `${hi2 - lo2}%` }}
                  transition={spring}
                />
                <motion.div
                  className="absolute top-1/2 h-3 w-3 -translate-x-1/2 -translate-y-1/2 rounded-full bg-blue ring-2 ring-panel"
                  initial={false}
                  animate={{ left: `${a}%` }}
                  transition={spring}
                />
                <motion.div
                  className="absolute top-1/2 h-3 w-3 -translate-x-1/2 -translate-y-1/2 rounded-full bg-lime ring-2 ring-panel"
                  initial={false}
                  animate={{ left: `${b}%` }}
                  transition={spring}
                />
              </div>
              <div
                className={`flex items-center justify-end border-t border-line t-small font-medium tabular-nums ${
                  real ? "text-lime" : "text-dim"
                }`}
              >
                {fmtPts(lift)}
              </div>
              <span className="sr-only">
                {MODE_INFO[m].label}: fails {fmtPct(a)} with nothing changed, {fmtPct(b)} on the broken version, lift {fmtPts(lift)} points.
              </span>
            </div>
          );
        })}
      </div>
    </figure>
  );
}
