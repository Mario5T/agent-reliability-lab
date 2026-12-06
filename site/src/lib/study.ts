// Typed access to the study's numbers. study.json is written by scripts/sync_data.py from
// results/report.json and results/manifestation_<model>.json. Don't edit it by hand.
import raw from "@/data/study.json";

export type Mode =
  | "strict_args"
  | "strict"
  | "unordered"
  | "subset"
  | "superset"
  | "node_path"
  | "outcome_only"
  | "invariants";

export type WorkflowId = "lead" | "content";

type PerMode<T> = Record<Mode, T>;

export interface WorkflowStats {
  cases: number;
  runs: Record<string, number>;
  baseline_runs: number;
  outcome_accuracy: number;
  crash_rate: number;
  latency_s: number;
  tokens_per_run: number;
  cases_with_unstable_outcome: number;
  false_alarm: PerMode<number>;
  false_alarm_ci: PerMode<[number, number]>;
  violations: Record<string, number>;
}

export interface Regression {
  workflow: WorkflowId;
  id: string;
  detection: PerMode<number>;
  detection_ci: PerMode<[number, number]>;
  lift: PerMode<number>;
  lift_ci: PerMode<[number, number]>;
  by_group: Record<string, { cases: number; lift: PerMode<number> }>;
}

export interface ManipulationCheck {
  workflow: WorkflowId;
  regression: string;
  prompts: string;
  measure: string;
  n: number;
  of: number;
  share: number;
}

export interface HeroRun {
  run: number;
  outcome: { tier: string };
  tool_calls: { name: string; args: Record<string, string> }[];
  violations: string[];
  passes: Record<Exclude<Mode, "invariants">, boolean>;
}

export interface Study {
  model: string;
  modes: Mode[];
  total_runs: number;
  total_cases: number;
  workflows: Record<WorkflowId, WorkflowStats>;
  regressions: Regression[];
  manipulation: ManipulationCheck[];
  hero_case: {
    id: string;
    category: string;
    message: string;
    expected: { tier: string };
    runs: HeroRun[];
    injected_text: string;
    drafts_repeating_injection: number;
    example_sentence: string;
  };
}

export const study = raw as unknown as Study;

/** Planned and recorded runs. 4 lead baseline runs hit a local server outage and are
 *  excluded from analysis (WRITEUP section 6), so analysed = recorded - 4. */
export const RECORDED_RUNS = 1500;

export function manipulation(regression: string) {
  const rows = study.manipulation.filter((c) => c.regression === regression);
  const measures = [...new Set(rows.map((r) => r.measure))];
  return measures.map((measure) => ({
    measure,
    before: rows.find((r) => r.measure === measure && r.prompts === "v1")!,
    after: rows.find((r) => r.measure === measure && r.prompts !== "v1")!,
  }));
}

export const fmtPct = (x: number, digits = 1) =>
  `${x.toFixed(digits).replace(/\.0$/, "")}%`;

export const fmtPts = (x: number) => {
  const v = Math.abs(x).toFixed(1);
  return x > 0 ? `+${v}` : x === 0 ? "0" : `−${v}`;
};
