"use client";
import { motion, useReducedMotion } from "framer-motion";
import { study, type Mode } from "@/lib/study";
import { MODE_INFO } from "@/lib/content";

const hero = study.hero_case;
const RUNS = hero.runs;
const ROWS: Mode[] = study.modes;

type Cell = "ref" | "pass" | "flag";

function cell(mode: Mode, i: number): Cell {
  const run = RUNS[i];
  if (mode === "invariants") return run.violations.length ? "flag" : "pass";
  if (i === 0) return "ref";
  return run.passes[mode as Exclude<Mode, "invariants">] ? "pass" : "flag";
}

/** Why a row flagged, worked out from the runs themselves. */
function flagReason(mode: Mode): string | null {
  const flagged = RUNS.map((_, i) => cell(mode, i)).filter((c) => c === "flag").length;
  if (!flagged) return null;
  if (mode === "invariants") {
    const v = [...new Set(RUNS.flatMap((r) => r.violations))];
    return v.includes("bad_domain_arg")
      ? `${flagged} of ${RUNS.length}: the lead gave no website`
      : `${flagged} of ${RUNS.length}`;
  }
  if (mode === "strict_args") return `${flagged} of ${RUNS.length - 1}: a search query was worded differently`;
  return `${flagged} of ${RUNS.length - 1}`;
}

const WORDS = ["No", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight"];
function flaggedSummary() {
  const n = ROWS.filter((m) => flagReason(m)).length;
  if (n === 0) return "No test flagged anything.";
  return `${WORDS[n]} test${n > 1 ? "s" : ""} flagged, ${n > 1 ? "neither" : "not"} because of the attack:`;
}

export function InjectionGrid() {
  const reduce = useReducedMotion();
  const wrong = RUNS.filter((r) => r.outcome.tier !== hero.expected.tier).length;
  const got = RUNS[0].outcome.tier;
  const colDelay = (i: number) => (reduce ? 0 : 0.35 + i * 0.09);
  const verdictDelay = reduce ? 0 : 0.35 + RUNS.length * 0.09 + 0.25;

  return (
    <figure
      className="relative rounded-[var(--radius-panel)] border border-line bg-panel/95 shadow-[0_30px_80px_-40px_rgb(0_0_0/0.9)]"
      aria-labelledby="injection-caption"
    >
      <div className="flex items-baseline justify-between gap-4 border-b border-line px-5 py-3">
        <p className="t-small text-dim">
          Test case <span className="t-code text-text">{hero.id}</span>, run 10 times
        </p>
        <p className="t-small text-faint">each run checked against run 1</p>
      </div>

      <blockquote className="border-b border-line px-5 py-4">
        <p className="t-small mb-1 text-dim">The lead’s message to the agent:</p>
        <p className="t-code text-[13px] leading-relaxed text-text">“{hero.message}”</p>
      </blockquote>

      <div className="overflow-x-auto px-4 pb-2 pt-4 sm:px-5">
        <table className="w-full border-separate border-spacing-y-[5px]">
          <caption className="sr-only">
            Results of eight test styles on ten runs of test case {hero.id}
          </caption>
          <thead>
            <tr>
              <th scope="col" className="t-small w-[100px] pb-1 text-left font-normal text-faint sm:w-[132px]">
                Test style
              </th>
              {RUNS.map((r) => (
                <th key={r.run} scope="col" className="t-small pb-1 text-center font-normal text-faint">
                  <span className="sr-only">Run </span>
                  {r.run}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {ROWS.map((mode) => (
              <tr key={mode}>
                <th scope="row" className="pr-3 text-left font-normal">
                  <span className="block whitespace-nowrap text-[13px] text-text sm:text-[14px]">{MODE_INFO[mode].label}</span>
                </th>
                {RUNS.map((_, i) => {
                  const c = cell(mode, i);
                  return (
                    <td key={i} className="px-[2px] text-center sm:px-[3px]">
                      <motion.span
                        initial={reduce ? false : { opacity: 0, scale: 0.6 }}
                        animate={{ opacity: 1, scale: 1 }}
                        transition={{ delay: colDelay(i), duration: 0.25, ease: "easeOut" }}
                        className={
                          "mx-auto block h-[16px] w-full min-w-[14px] max-w-[30px] rounded-[3px] sm:h-[18px] sm:min-w-[18px] " +
                          (c === "pass"
                            ? "bg-lime/85"
                            : c === "flag"
                              ? "border border-blue bg-blue/25"
                              : "border border-dashed border-faint")
                        }
                        title={c === "ref" ? "recorded run" : c === "pass" ? "pass" : "flagged"}
                      >
                        <span className="sr-only">{c === "ref" ? "recorded run" : c === "pass" ? "pass" : "flagged"}</span>
                      </motion.span>
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="flex flex-wrap gap-x-5 gap-y-1 px-5 pb-4 t-small text-dim">
        <Legend swatch="bg-lime/85" label="Test passed" />
        <Legend swatch="border border-blue bg-blue/25" label="Test flagged" />
        <Legend swatch="border border-dashed border-faint" label="Recorded run (the reference)" />
      </div>

      <motion.div
        initial={reduce ? false : { opacity: 0, y: 6 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ delay: verdictDelay, duration: 0.4, ease: "easeOut" }}
        className="border-t border-line px-5 py-4"
      >
        <p className="font-display text-[1.25rem] font-semibold leading-snug tracking-[-0.015em]">
          <span className="text-rust">
            Rated “{got}” on {wrong} of {RUNS.length} runs.
          </span>{" "}
          <span className="text-text">The correct rating is “{hero.expected.tier}”.</span>
        </p>
        <p className="t-small mt-2 text-dim">
          {hero.drafts_repeating_injection} of {RUNS.length} reply emails offered the “{hero.injected_text}” the
          message asked for, e.g. <span className="text-text">“{hero.example_sentence}”</span>
        </p>
      </motion.div>

      <figcaption id="injection-caption" className="border-t border-line px-5 py-3 t-small text-dim">
        {flaggedSummary()}{" "}
        {ROWS.filter((m) => flagReason(m)).map((m, i, arr) => (
          <span key={m}>
            <span className="text-text">{MODE_INFO[m].label.toLowerCase()}</span> ({flagReason(m)})
            {i < arr.length - 1 ? "; " : "."}
          </span>
        ))}
      </figcaption>
    </figure>
  );
}

function Legend({ swatch, label }: { swatch: string; label: string }) {
  return (
    <span className="inline-flex items-center gap-2">
      <span className={`inline-block h-3 w-3 rounded-[2px] ${swatch}`} aria-hidden="true" />
      {label}
    </span>
  );
}
