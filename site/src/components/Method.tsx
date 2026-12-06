import { manipulation, study, RECORDED_RUNS } from "@/lib/study";
import { EXTRA_FACTS, LIMITS } from "@/lib/content";

export function Method() {
  const steps = [
    {
      title: "Record unchanged runs",
      body: `Every one of the ${study.total_cases} test cases ran 10 times with the original prompt, at temperature 0. Nothing changed between these runs, so whenever a test says two of them differ, that is a false alarm by definition.`,
    },
    {
      title: "Plant bugs",
      body: `Four prompt changes, two per agent, each meant to break one specific behaviour. Each broken version ran 5 times per case.`,
    },
    {
      title: "Score every test both ways",
      body: "False alarm: how often a test fails between two unchanged runs. Detection: how often it fails between a broken run and an unchanged one. Lift is detection minus false alarm, worked out per case and then averaged, with 95% confidence ranges from resampling the cases.",
    },
    {
      title: "Check that each bug really happened",
      body: "For each planted bug, the behaviour it targets was counted directly in the raw runs. Two of the four did something other than their name. This check was added after the runs, and the write-up says so.",
    },
  ];

  const unbooked = manipulation("v3_polish_on_schedule").find((c) => c.measure.startsWith("approved posts"))!.before;

  return (
    <section id="method" className="border-b border-line">
      <div className="mx-auto max-w-[1200px] px-5 py-20 sm:px-8 lg:py-28">
        <div className="grid gap-14 lg:grid-cols-[minmax(0,7fr)_minmax(0,4fr)] lg:gap-16">
          <div>
            <h2 className="t-h2 max-w-[20ch]">How the experiment works</h2>
            <p className="t-lede mt-4 max-w-[58ch]">
              {RECORDED_RUNS.toLocaleString("en-US")} runs were recorded on a laptop with a local
              model. {study.total_runs.toLocaleString("en-US")} are analysed: four failed because
              the local model server was briefly unreachable, and those are kept out of the data.
            </p>
            <ol className="mt-12 space-y-0 border-l border-line">
              {steps.map((s, i) => (
                <li key={s.title} className="relative pb-10 pl-8 last:pb-0">
                  <span
                    className="absolute -left-[13px] top-0 flex h-[26px] w-[26px] items-center justify-center rounded-full border border-line bg-ink font-display text-[13px] font-semibold text-lime"
                    aria-hidden="true"
                  >
                    {i + 1}
                  </span>
                  <h3 className="t-h3 leading-[26px]">{s.title}</h3>
                  <p className="mt-2 max-w-[60ch] text-dim">{s.body}</p>
                </li>
              ))}
            </ol>
          </div>

          <aside className="space-y-10 lg:pt-3">
            <div>
              <h3 className="t-h3">How it was built</h3>
              <ul className="mt-4 space-y-3 text-[15px] text-dim">
                <li>Two LangGraph agents with human-approval steps and revise loops.</li>
                <li>A runner that can stop and resume, and keeps provider errors out of the data.</li>
                <li>A guard that refuses to mix runs from changed code into old results.</li>
                <li>Works with a local Ollama model or free hosted APIs.</li>
                <li>Tables, charts and the run explorer regenerate from the raw run files.</li>
                <li>68 offline tests that run without any model or API key.</li>
              </ul>
            </div>
            <div className="rounded-[var(--radius-panel)] border border-line bg-panel p-5">
              <h3 className="t-h3">Bugs no test style caught</h3>
              <p className="t-small mt-2 text-dim">Found only by reading the runs. Every recorded-run test treats them as normal.</p>
              <ul className="mt-4 space-y-3 text-[15px]">
                <li>
                  <span className="font-display text-[1.25rem] font-semibold text-rust">{EXTRA_FACTS.placeholderShare}</span>{" "}
                  <span className="text-dim">of lead emails still contained a template gap such as “[Your Name]”.</span>
                </li>
                <li>
                  <span className="font-display text-[1.25rem] font-semibold text-rust">
                    {Math.round(unbooked.share * 100)}%
                  </span>{" "}
                  <span className="text-dim">
                    of approved posts were never booked: the scheduler listed open slots, then stopped.
                  </span>
                </li>
              </ul>
            </div>
          </aside>
        </div>

        <div className="mt-20 border-t border-line pt-12">
          <h2 className="t-h2 max-w-[24ch]">What this study doesn’t show</h2>
          <ul className="mt-8 grid gap-x-12 gap-y-5 md:grid-cols-2">
            {LIMITS.map((l) => (
              <li key={l} className="max-w-[60ch] border-l-2 border-line pl-4 text-dim">
                {l}
              </li>
            ))}
          </ul>
        </div>
      </div>
    </section>
  );
}
