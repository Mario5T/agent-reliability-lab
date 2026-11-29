# agent-reliability-lab

**Question:** when you regression-test an LLM agent in CI, which assertion style gives the
best trade-off between *false alarms* (tests fail although nothing changed) and *detection*
(tests fail when something really broke)?

**Status:** study complete on one local model (`ollama:qwen2.5:7b`, 1,500 runs, Nov 2026).
Full write-up: [`docs/WRITEUP.md`](docs/WRITEUP.md). Every run can be browsed in
`docs/explorer_ollama_qwen2.5_7b.html`.

## Results at a glance
False alarms: how often each test fails when nothing changed. Lift: how much more often it
fails on a broken prompt than on its own noise, for the one seeded regression that did exactly
what it says (the lead agent skipping a tool in 100% of research runs).

| mode | false alarms, lead | false alarms, content (revise loop) | lift, lead tool dropped |
|---|---|---|---|
| strict_args | 4.7% | 33.0% | +84 |
| strict | 1.2% | 17.6% | +88 |
| unordered | 1.2% | 17.6% | +88 |
| subset | 0.6% | 9.5% | +1 |
| superset | 0.6% | 9.5% | +87 |
| node_path | 0.0% | 21.9% | 0 |
| outcome_only | 0.0% | 14.6% | 0 |
| invariants | 3.6%* | 57.5%* | −4 |

\*Share of unchanged runs that break a rule; mostly stable bugs, not noise (see write-up 4.1).

Main findings:
- Noise depends more on the workflow than on the test style: ≤5% for every style without
  loops, 10–33% for trajectory styles with a revise loop.
- Comparing tool names caught a dropped tool with about +87 points of lift; graph-path and
  outcome-only tests caught nothing; `subset` is blind to a dropped tool by design.
- Two of four seeded regressions didn't do what their names said, and a removed guardrail
  changed only the email text, which no trajectory test can see. Check that a regression
  happened before trusting detection rates.
- Stable is not correct: a prompt-injection lead fooled the agent on 10 of 10 runs, with zero
  false alarms in every reference test.

## How it works

1. Run every test case N times with the same model + prompt (nothing changes between runs).
2. For each assertion mode, compare runs pairwise. Since nothing changed, every failure is a
   false alarm.
3. Run the same cases with a deliberately broken prompt version (a seeded regression).
4. Check those runs against the baseline recordings. Every failure is a correct detection.

Assertion modes (`lab/assertions.py`):

| mode | passes when |
|---|---|
| `strict_args` | same tool calls, same order, same arguments |
| `strict` | same tool names in the same order |
| `unordered` | same tool names, any order |
| `subset` | no tool the baseline didn't use |
| `superset` | every tool the baseline used |
| `node_path` | same path through the graph |
| `outcome_only` | same final outcome |
| `invariants` | no baseline at all: workflow rules hold (e.g. approved text == published text) |

## Workflows

- **`lead`** (`demo/lead_pipeline.py`, 45 cases in `data/leads.jsonl`): qualify → research
  tool loop → draft email → human approval → CRM write.
  Seeded regressions: `v2_no_pricing_rule`, `v3_skip_news`.
- **`content`** (`demo/content_pipeline.py`, 30 cases in `data/content_briefs.jsonl`):
  draft post with brand and product lookups → rule check → revise loop (max 2) → human
  approval → schedule tool loop. Fictional brand.
  Seeded regressions: `v2_no_lookup`, `v3_polish_on_schedule`.

The tools and data are fake and deterministic, so any variation comes from the model.

## Setup (Windows)

Easiest: double-click `setup.bat`. It creates `.venv`, installs packages and runs the offline tests.

Or manually in PowerShell:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m pytest -q          # offline, no API key needed
```

## Dry run without an API key

`--model fake:noisy` uses a rule-based fake model with random slips built in. Use it to check
that everything works on your machine and to see what the reports look like. **Its numbers
mean nothing about real models.**

```powershell
python -m scripts.run_repeats --workflow lead --model fake:noisy --n 5
python -m scripts.run_repeats --workflow lead --model fake:noisy --n 3 --prompts v3_skip_news
python -m scripts.analyze "results/lead__fake*.jsonl" --baseline v1
```

## Using a free API key

1. Put your key in `.env` (setup.bat creates it from `.env.example`). Never commit it.
2. Pick one model string and **never change it during the study**:

| provider | `--model` | key in .env |
|---|---|---|
| Google AI Studio (Gemini) | `google_genai:<model name>` | `GOOGLE_API_KEY` |
| Groq | `groq:<model name>` | `GROQ_API_KEY` |
| OpenRouter | `openrouter:<vendor/model:free>` | `OPENROUTER_API_KEY` |
| OpenAI | `openai:<model name>` | `OPENAI_API_KEY` |
| Ollama (local, no key, no limits) | `ollama:<model name>` | none |

Check the provider's site for the current free model names and rate limits, and set
`--rpm` below the limit (default 10 requests per minute, across all workers).

**What "consistent across keys" means here.** No setup makes an LLM give identical answers
every run. That variation is what this project measures. What *is* guaranteed:

- **The key never changes results.** Only an 8-character fingerprint of the key is stored.
  `analyze` compares same-key and different-key run pairs, so you can show this with data.
- **Swapping keys loses nothing.** When a key runs out (daily quota, bad key, rate limit that
  never clears), the batch stops cleanly and keeps every finished run. Put the new key in
  `.env` and run the **same command** again. It only does the missing runs.
- **Provider errors are never counted as agent failures.** Rate limits, 5xx and network
  errors are retried per call with backoff. Nothing provider-related is written to results.
- **No silent mixing.** A results file refuses new runs if the code, prompts, world data or
  a test case changed since it was recorded (use `--tag` for a fresh file). `analyze` warns
  if the provider served more than one model version under the same model string.

## Running the study

**One click, local and free:** `run_study.bat` runs the whole plan on `ollama:qwen2.5:7b`
(baseline ×10, each regression ×5, both workflows). It works in two passes:
1. **Pilot pass** (about an hour, 525 runs): every step at 3 baseline / 2 regression runs per case, then
   `docs/results_<model>_pilot.md`. Every table exists, with wide confidence intervals.
2. **Full pass**: tops everything up to 10 / 5, then `docs/results_<model>.md`.

It's resumable: close it any time and double-click again. Runs go round-robin over cases, so a
stopped batch is still balanced. Tables from whatever is recorded so far:
`python -m scripts.run_study --model ollama:qwen2.5:7b --report-only`
(writes `docs/results_<model>_partial.md`). Every report also gets SVG figures in
`docs/figures/<report>/` (`scripts/figures.py`).

**Results explorer.** `explorer.bat` builds and opens `docs/explorer_<model>.html`: one page,
works offline, no server. Pick a workflow and a regression to see false alarms against
detection per mode, lift per case group and what the regression changed in the prompt. Then
click any case to see every recorded run side by side: tool calls (extra, changed and missing
calls highlighted against the first baseline run), path, outcome against its label, rule
violations and the model's text. `run_study` rebuilds it with every report.
Want to see it before real runs exist? `explorer.bat demo` records a fake-model study in
seconds and opens that (fake numbers mean nothing).

Checks before a long run: `ollama_smoke.bat` (does it work at all?) and `hard_check.bat`
(5–10 min: ambiguous, edge, pricing-bait and injection cases, plus two regressions where the
invariant should fire). Both write to `results/ollama_smoke.log` and to `*__smoke-*.jsonl`
files, which the study report never reads.

Step by step, for any provider:

```powershell
# 1. smoke test: 3 cases x 3 runs (cheap)
python -m scripts.run_repeats --workflow lead --model groq:<model> --limit 3 --n 3

# 2. baseline: all cases x 10 runs (stop/resume as often as your key needs)
python -m scripts.run_repeats --workflow lead --model groq:<model> --n 10 --prompts v1

# 3. seeded regressions
python -m scripts.run_repeats --workflow lead --model groq:<model> --n 5 --prompts v3_skip_news
python -m scripts.run_repeats --workflow lead --model groq:<model> --n 5 --prompts v2_no_pricing_rule

# 4. results: false-alarm vs detection per mode, with 95% CIs, plus a markdown table
#    --by-category adds lift per case group (e.g. pricing-bait leads on their own)
python -m scripts.analyze "results/lead__groq*.jsonl" --baseline v1 --by-category --markdown docs/results.md
```

Same for `--workflow content`. Runs go to `results/<workflow>__<model>__<prompts>.jsonl`.

Detection alone is misleading: a mode that fails randomly 40% of the time also "detects" 40%
of regressions. The report's **lift** column (detection minus false alarm) is the number to read.
Keep fake and real results apart by filtering on the model in the file pattern, as above.

Run one case by hand: `python -m demo.lead_pipeline --model groq:<model>` or
`python -m demo.content_pipeline --model groq:<model> --id C16`.

## Layout

- `demo/` — the two workflows
- `data/` — test cases and the fake "world" (companies, products, calendar)
- `lab/` — assertion modes, runner (resume, retries, consistency guard), analysis, providers, fake model
- `scripts/` — `run_study` (whole plan), `run_repeats` (record runs), `analyze` (tables),
  `figures` (SVG charts), `explorer` + `explorer_template.html` (results explorer page),
  `manifestation` (did each seeded regression do what it says?)
- `tests/` — offline tests using a scripted fake model
- `docs/CONTEXT.md` — project state; paste into a new chat to resume
- `AGENTS.md`, `CLAUDE.md` — instructions that IDE coding agents read automatically
- `docs/WRITEUP.md` — the write-up; `docs/results_<model>.md`, `docs/manifestation_<model>.md`
  and `docs/figures/` are generated from the raw runs

## Related work

Run-to-run variation of agent trajectories is already measured (arXiv 2605.28840; DFAH,
arXiv 2601.15322 and 2607.20491). Regression-testing frameworks exist: AgentAssay
(2603.02601), AgentTrustCI (2611.06674), Chronicle record/replay (2609.20625), and
trajectory-judge (2609.00038) uses the same noise-corrected detection idea for LLM judges.
None of them compares assertion styles by false alarms on repeated live runs against
noise-corrected detection on seeded regressions (checked against full texts, Nov 2026).
Details in `docs/WRITEUP.md` section 2.
