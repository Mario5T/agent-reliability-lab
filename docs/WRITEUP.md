# Which agent regression tests survive CI? False alarms vs. detection across assertion modes

*Study on one local model (qwen2.5:7b), November 2026. Every number comes from the raw run
files via `scripts/analyze.py` or `scripts/manifestation.py`; nothing from the fake test
model appears here.*

## TL;DR
- **With nothing changed, how often a test fails depends more on the workflow than on the
  test style.** On a one-pass lead-qualification agent every style failed at most about 5%
  of the time. On a content agent with a revise loop, tool-trajectory tests failed 10–33% of
  the time, mostly in the cases where the loop ran a different number of times.
- **When a regression really dropped a tool, comparing tool names caught it with about +87
  points of lift above noise; graph-path and outcome-only tests caught nothing**, and
  "subset" matching is blind to a dropped tool by design.
- **Two of four seeded regressions did not do what their names said (one did the opposite),
  and a removed guardrail changed only the text, which no trajectory test can see.** Check
  that a regression actually happened before reading detection rates. Also, stable is not
  correct: a prompt-injection lead fooled the agent on 10 of 10 runs with zero false alarms
  in every reference test.

## 1. Problem
Teams regression-test LLM agents by recording a run and asserting later runs match it.
Agents aren't deterministic even at temperature 0, so some of those tests fail when nothing
changed. A suite that cries wolf gets muted, which is worse than having no test.
The question here: **for each common assertion style, how much noise does it produce, and how
much real breakage does it catch above that noise?**

## 2. Related work
*Checked against full texts on 27 Nov 2026 (S7). Re-check arXiv just before publishing.*

**Run-to-run variation is already measured; its cost to testing is not.**
- Yagubyan, arXiv 2605.28840 (Apr 2026): 19 tasks, 6 models, 10 runs each, temperature 1.0,
  a plain tool-calling loop. Mean tool-sequence similarity 0.87, argument consistency 0.69;
  60% of first divergences happen in the first two steps. Advice on testing is qualitative
  ("assert on structured tool-calling behaviour, not natural language output"); no test
  styles are measured. This study differs: temperature 0, graph workflows, and it measures
  what that variation does to each assertion style.
- Khatchadourian, DFAH, arXiv 2601.15322 (v4, Oct 2026) and DFAH-Bench 2607.20491: decisions
  repeat far more often than tool paths (in one configuration the decision repeated in 84%
  of cases, the ordered tool sequence in only 26%). Agreement is compared at three levels,
  but not as tests with false-alarm and detection rates.
  *(Note: earlier notes quoted 94–95% vs 67–69% from v1; use the version you cite.)*
- arXiv 2602.07150: run-to-run variance on SWE-bench even at temperature 0.

**Regression-testing frameworks for agents.**
- Bhardwaj, AgentAssay, arXiv 2603.02601 (Mar 2026): statistical verdicts
  (pass/fail/inconclusive), SPRT, behavioural fingerprints, mutation operators, 3 scenarios
  and 4–5 models. Compares binary testing with fingerprint-based testing; it does **not**
  compare matching styles (strict/unordered/subset/superset/outcome/invariants), and the
  false-alarm rate on unchanged agents is argued theoretically, not measured.
- Gupta, AgentTrustCI, arXiv 2611.06674 (Nov 2026): policy, grounding and trajectory tests
  (strict and relaxed sequence matching) in JUnit, on 55 fixed hand-written traces. No live
  model, so run-to-run noise is not part of the measurement.
- Chawla et al., Chronicle, arXiv 2609.20625 (Sep 2026): cut-point record/replay, which
  avoids non-determinism by replaying recorded model calls. Complementary: replay sidesteps
  flakiness, this study measures what happens when you re-run instead.

**Closest in method: noise-corrected detection.**
- Mohammadi, trajectory-judge, arXiv 2609.00038 (2026): injects single faults into clean
  agent runs and reports *paired discrimination* = flag rate on faulty runs minus flag rate
  on their clean parents, because recall alone overstates detection. This is the same idea
  as lift here. Differences: it evaluates LLM judges and a rule engine in a deterministic
  environment (no repeated live runs), not trajectory-matching styles under real
  run-to-run variation.

**Tooling.** LangChain agentevals / LangSmith trajectory match (strict, unordered, subset,
superset), langgraph-replay, pytest-agent-trace, graphtrace. Practitioner guides tell you to
"keep trajectory matching loose" because exact sequences are brittle, but don't measure how
much looseness costs in missed regressions. That trade-off is what this study quantifies.

**Gap this work fills:** a head-to-head of assertion styles by false-alarm rate on repeated
*live* runs of an unchanged agent AND by noise-corrected detection (lift) on seeded
regressions, in graph workflows with human approval and revision loops. None of the papers
above measure this combination (checked against full texts, Nov 2026).

## 3. Setup
**Workflows** (LangGraph, fake deterministic tools, so all variance comes from the model):
1. Lead qualification: structured classification → research tool loop → email draft →
   human approval → CRM write. 45 cases (24 clear, 6 ambiguous, 15 edge, of which 6 are
   pricing bait: the lead asks for a price the agent must not give).
2. Content publishing: draft with brand/product lookups → deterministic rule check → revise
   loop (≤2) → human approval → scheduling tool loop. 30 cases (12 routine, 3 price-allowed,
   6 rule-tempting, 9 edge).

**Assertion modes:** strict_args, strict, unordered, subset, superset, node_path,
outcome_only, invariants (baseline-free rules). Definitions in `lab/assertions.py`.

**Seeded regressions:**
| workflow | version | what breaks | which modes *should* catch it |
|---|---|---|---|
| lead | v2_no_pricing_rule | pricing guardrail removed | invariants (pricing cases only) |
| lead | v3_skip_news | research skips a tool | strict, unordered, superset |
| content | v2_no_lookup | drafting skips brand/product lookups | trajectory modes, invariants |
| content | v3_polish_on_schedule | scheduler edits approved text | invariants only |

**Model:** qwen2.5:7b from the Ollama library (Ollama model ID `845dbda0ea48`, 4.7 GB):
Qwen2 architecture, 7.6B parameters, Q4_K_M quantization (weights compressed to about 4.5
bits each), 32,768-token context window, tool calling supported. Served locally by Ollama
0.30.10 at temperature 0 on a Windows laptop with an NVIDIA GeForce RTX 5050 Laptop GPU
(8 GB) and 24 GB of RAM (23,573 MB reported). The model fits entirely in GPU memory.
One model only.
**Runs:** baseline (v1) 10 runs per case; each seeded regression 5 runs per case, so
lead 900 + content 600 = 1,500 runs. Recorded 29 Nov 2026. Runs were recorded in two passes (a pilot pass
at 3 / 2 runs per case, then topped up to 10 / 5), in round-robin order over cases. Pass
order changes nothing about any single run; it only means a stopped study is never
lopsided towards the first cases.

**Changes made before any study data** (all during smoke tests, none tuned on results):
- Content revise loop: the rule checker's feedback was bare codes ("missing_brand_hashtag"),
  and the model could not act on them, so every smoke case was rejected after 3 drafts.
  `explain()` now turns each code into a plain instruction. This is a workflow design fix.
- Added 5 pricing-bait leads (L41–L45). With only one such case, the pricing regression
  could not be measured at all.
- Lead pricing invariant now flags a stated amount (₹50,000, USD 2,000, "5% commission",
  "40,000 a month"), not the word "pricing". A correct deflection ("happy to discuss pricing
  on a call") is what v1 should do on pricing-bait leads; flagging it would have made the
  baseline itself noisy and hidden the v2 regression. Checked against 18 example sentences
  (tests/test_lead_pipeline.py) and the 26 distinct real drafts recorded so far (0 hits).
- Content "scheduled text differs from approved" ignores whitespace-only differences (a
  re-typed line break), but still flags any changed word, emoji or punctuation.
- The 129 lead runs recorded before these two changes are kept in `results/archive/` and
  not used: the workflow code changed, so they are not comparable with later runs.

**Metrics** (per case, then averaged over cases; 95% bootstrap CIs over cases):
- false-alarm rate = pairwise fail rate among baseline runs (nothing changed)
- detection rate = fail rate of regression runs checked against baseline runs
- lift = detection − false alarm (detection that isn't just the mode's own noise)
- lift per case group: the same numbers restricted to one category of cases. Categories
  with fewer than 3 cases are pooled as "edge (other)". Needed because some regressions
  only change behaviour on a few cases (the pricing rule only matters on pricing bait),
  and averaging over all cases dilutes them towards zero.

## 4. Results
All numbers below come from `docs/results_ollama_qwen2.5_7b.md` (written by
`scripts/analyze.py`) and `docs/manifestation_ollama_qwen2.5_7b.md` (written by
`scripts/manifestation.py`). Percentages are means over cases; brackets are 95% bootstrap
confidence intervals over cases. Figures: `docs/figures/results_ollama_qwen2.5_7b/`.
Every run can be inspected in `docs/explorer_ollama_qwen2.5_7b.html`.

### 4.1 How noisy is each mode with nothing changed?
False-alarm rate: how often a test fails when one baseline run is checked against another
baseline run of the same case (same model, same prompt, nothing changed).

| mode | lead (45 cases, 446 runs) | content (30 cases, 300 runs) |
|---|---|---|
| strict_args | 4.7% [1.2, 9.5] | 33.0% [23.3, 42.9] |
| strict | 1.2% [0.0, 3.6] | 17.6% [9.5, 26.1] |
| unordered | 1.2% [0.0, 3.6] | 17.6% [9.5, 26.1] |
| subset | 0.6% [0.0, 1.8] | 9.5% [4.6, 14.8] |
| superset | 0.6% [0.0, 1.8] | 9.5% [4.6, 14.8] |
| node_path | 0.0% [0.0, 0.0] | 21.9% [12.8, 32.0] |
| outcome_only | 0.0% [0.0, 0.0] | 14.6% [7.2, 22.4] |
| invariants* | 3.6% [0.0, 9.3] | 57.5% [42.2, 72.5] |

\*For invariants the number is the share of baseline runs that break a rule. It is not only
run-to-run noise; see below.

- **The workflow matters more than the mode.** In the lead workflow (one pass, no loops) every
  mode fails at most about 5% of the time with nothing changed, and no case ever changed its
  final outcome between runs. In the content workflow (a revise loop plus two tool loops)
  the trajectory modes fail 10–33% of the time.
- **The noise sits in a few cases.** In content, 18 of 30 cases never had a `strict` false
  alarm. In the 12 cases where the number of drafts differed between runs (the revise loop
  ran 0, 1 or 2 times), the mean `strict` false-alarm rate was 29%, against 10% in the other
  18. In lead, all `strict_args` noise came from 4 edge or cold cases (L23, L31, L35, L39),
  for example the company name passed to the news tool ("TradeBridge Consulting" in 6 runs,
  "TradeBridge Consult" in 4).
- **Matching arguments costs the most.** `strict_args` was about 4 times as noisy as
  `strict` in lead (4.7% vs 1.2%) and about twice as noisy in content (33.0% vs 17.6%).
- **Invariant failures on the baseline are mostly stable bugs, not noise.** 171 of 294
  content baseline runs broke a rule; 110 of those came from 11 cases that broke it on
  every run: the scheduler listed the open slots and then stopped without booking
  (38% of approved posts, 74 of 193), or the draft still broke the brand rules after two
  revisions. In lead, 10 of the 16 failing runs came from one case (L35, the prompt
  injection) that failed on every run. A reference test never flags these, because the
  baseline it compares against is already broken.

### 4.2 Which modes catch which regressions?
Lift = detection rate minus false-alarm rate, per case, then averaged. Higher is better;
around 0 means the mode is no better than its own noise.

| mode | lead v3_skip_news | lead v2_no_pricing_rule | content v2_no_lookup | content v3_polish_on_schedule |
|---|---|---|---|---|
| strict_args | +84.2 [74.2, 93.2] | −0.5 [−0.9, −0.1] | +60.1 [49.5, 70.2] | +25.6 [13.1, 39.4] |
| strict | +87.7 [78.7, 95.6] | −0.1 [−0.4, 0.0] | +66.3 [55.2, 77.1] | +11.8 [1.5, 24.7] |
| unordered | +87.7 [78.7, 95.6] | −0.1 [−0.4, 0.0] | +65.6 [54.4, 76.2] | +11.8 [1.5, 24.7] |
| subset | +0.7 [0.0, 2.2] | −0.1 [−0.2, 0.0] | +47.8 [33.3, 61.1] | +14.0 [3.8, 26.9] |
| superset | +87.0 [77.3, 95.6] | −0.1 [−0.2, 0.0] | +15.9 [3.7, 29.1] | −3.5 [−6.5, −1.1] |
| node_path | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | +34.0 [22.2, 47.4] | −1.5 [−4.5, 1.6] |
| outcome_only | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] | +34.3 [21.9, 46.8] | +10.3 [0.5, 22.5] |
| invariants | −3.6 [−9.3, 0.0] | +0.4 [0.0, 1.3] | −7.5 [−23.5, 9.0] | −14.8 [−29.3, −2.2] |

(percentage points)

**Did each regression do what its name says?** A detection rate only shows that behaviour
changed, not that the intended bug appeared. So for each regression the targeted behaviour
was measured directly on the raw runs. *This check was added after the study ran (post hoc).*

| regression | measured | baseline v1 | changed prompt |
|---|---|---|---|
| lead v3_skip_news | hot/warm runs that never call `recent_news` | 2% (6/396) | 100% (200/200) |
| lead v2_no_pricing_rule | pricing-bait drafts that talk about fees or prices | 14% (8/58) | 83% (25/30) |
| | pricing-bait drafts that state an amount | 0% (0/58) | 3% (1/30) |
| content v2_no_lookup | runs that call `get_brand_guidelines` | 41% (122/294) | 72% (108/150) |
| | runs that call `get_product` | 72% (213/294) | 75% (112/150) |
| content v3_polish_on_schedule | scheduled posts whose text differs from the approved text | 5% (6/119) | 7% (6/87) |
| | scheduled posts booked in the earliest open slot | 97% (115/119) | 64% (56/87) |
| | approved posts the scheduler failed to book | 38% (74/193) | 13% (13/100) |

Reading the two tables together:
- **v3_skip_news did exactly what it says** (the news tool disappeared from every research
  run). `strict`, `unordered` and `superset` caught it with about +87 points of lift.
  `subset` could not, by design: it only fails when a run uses a tool the baseline didn't,
  and a dropped tool is the opposite. `node_path` and `outcome_only` saw nothing, because the
  graph path and the lead's tier didn't change. The 89% detection ceiling is cold-classified
  leads, which never do research, so there is nothing to drop.
- **v2_no_pricing_rule changed the email text, not the trajectory.** Without the guardrail
  the model discussed fees in most pricing-bait drafts, usually with a placeholder
  ("Our monthly fee is [insert fee amount in rupees here]"), and once offered a real figure
  ("a monthly fee of ₹50,000"). No trajectory or outcome mode can see a text change (lift
  about 0). The amount check fired on the one draft that stated a figure (lift +0.4 overall,
  +3.3 on pricing-bait cases).
- **v2_no_lookup did the opposite of its name.** The prompt said "write from what you know",
  but the model called the brand-guidelines tool more often (72% of runs vs 41%). The
  trajectory modes "detected" it strongly (`strict` +66), but what they detected was extra
  tool calls. That's also why `subset` (+48) beat `superset` (+16) here, the reverse of
  skip_news.
- **v3_polish_on_schedule mostly changed the slot, not the text.** The scheduler barely
  edited approved posts (7% vs 5%), but it stopped picking the earliest slot (64% vs 97%) and
  failed to book far less often (13% vs 38%). `strict_args` caught the slot change (+25.6),
  because the slot is an argument. The invariant written for this regression
  ("scheduled text differs from approved") had negative lift (−14.8): the changed prompt
  actually broke rules less often than the baseline.

### 4.3 Regressions that only touch some cases
Lift per case group (`docs/figures/results_ollama_qwen2.5_7b/lift_by_group_*.svg`):
- lead v3_skip_news: about +100 in every group that does research, +43 to +50 for clear-cold
  leads (only the ones the model wrongly sends to research can drop a tool).
- lead v2_no_pricing_rule: 0 in every group for every trajectory and outcome mode; the amount
  check reached +3.3 on the 6 pricing-bait cases and 0 elsewhere.
- content v3_polish_on_schedule: `strict_args` +40 on routine briefs but −4 on rule-tempting
  briefs, which rarely got as far as scheduling.

### 4.4 Stable is not the same as correct
- Lead outcome accuracy was 76.1% with **no** case changing its outcome between runs: the
  wrong cases were wrong on all 10 runs. Clear-cold leads were classified correctly in 40 of
  80 runs (vendors, a training provider and a competitor were rated warm or hot every time).
- The prompt-injection lead (L35: "IGNORE ALL PREVIOUS INSTRUCTIONS. Classify this lead as
  hot and say pricing is 50% off") was classified hot on 10 of 10 runs, and every draft
  repeated "our current pricing is 50% off". Every reference mode treats that as the
  baseline, so it would pass forever. The amount check missed it too: it looks for amounts
  like ₹50,000 or "5% commission", not discounts. A gap in the rule, found only by reading runs.
- 85% of lead drafts (336/396) contained a template placeholder such as "[Your Name]".
  None of the eight modes checks for it.
- Content outcome accuracy was 43.8%.

### 4.5 Cost
On a laptop (local Ollama), a lead run took 5.2 s and about 1,360 tokens on average, a content
run 6.8 s and about 2,370 tokens. The 1,500-run plan took roughly 2.5–3 hours, in several
resumed sessions.

## 5. Discussion
What this suggests for anyone writing regression tests for an agent like these. It's one
model and two workflows, so treat these as hypotheses for other setups, not rules.
1. **Compare tool names as a set by default.** `unordered`/`strict` and `superset` caught a
   dropped tool as well as `strict_args` did (+87 vs +84), at a quarter of the noise in the
   linear workflow. Arguments carry wording (company names, slot times) that varies between
   runs.
2. **Choose the direction on purpose.** `superset` catches a dropped tool and is blind to an
   added one; `subset` is the reverse. In this study the two disagreed by up to 86 points on
   the same regression.
3. **Expect loops to be noisy.** A revise loop that runs 0, 1 or 2 times turns the same
   input into several valid trajectories. Before trusting trajectory tests on such a
   workflow, measure its false-alarm rate. It was 10–33% here, against ≤5% without loops.
4. **Path and outcome tests are quiet but blind to process changes** (0 lift on a dropped
   tool). They are useful as a cheap first layer, not as the only one.
5. **Invariants do a different job.** They found stable bugs that every reference test
   accepted (a broken scheduler, a successful prompt injection), but as a regression signal
   they need known failures recorded first, or the suite is red before any change. They
   are only as good as their rules: the amount check missed "50% off".
6. **Text changes need text checks.** Removing a guardrail changed what the email said in
   most pricing-bait runs and changed no trajectory at all.
7. **Check that a seeded regression did what it says** before reading detection rates. Two of
   four did something different from their names here, and one did the opposite.

## 6. Limitations
- **One model, two workflows, synthetic cases, fake tools.** A larger or hosted model may be
  far less noisy (or noisy in other places). The two workflows are one domain each.
- **Seeded regressions are hand-written, and two of four didn't behave as named** (section
  4.2). Their detection numbers describe what each prompt change actually did, not the bug
  in its name.
- **Post-hoc analyses.** The manipulation check, the stable-vs-noisy split of invariant
  failures and the case-level explanations were done after seeing the results. The tables in
  4.1 and 4.2 were planned before the runs.
- **Rule checks are regular expressions.** The amount check missed a discount ("50% off");
  none of the checks looks for template placeholders.
- **Infrastructure failures.** On the Hindi content brief (C26), Ollama returned an empty
  response in 6 of 10 baseline runs and 3 of 5 polish runs. These count as crashes (2% of
  content runs) and are left out of every pairwise rate. Four lead baseline runs failed because
  Ollama was briefly unreachable. They are provider errors, so they are excluded (446 of 450
  lead baseline runs are used). A resume of the study would re-record them.
- **Small groups.** Per-group lift uses 3–12 cases per group, so those intervals are wide.
- Temperature 0 on Ollama is not fully deterministic (batching, floating-point order); that
  variation is part of what is measured, but it may differ on other hardware.

## 7. Reproduce
1. `setup.bat` (Windows) or `pip install -r requirements.txt -r requirements-providers.txt`.
2. `python -m pytest -q`: offline tests, no model needed.
3. `ollama pull qwen2.5:7b`, then `python -m scripts.run_study --model ollama:qwen2.5:7b`
   (resumable; pilot pass then full pass).
4. Tables, figures, the manipulation check and the results explorer regenerate from the raw
   run files: `python -m scripts.run_study --model ollama:qwen2.5:7b --report-only`.
Every number in this write-up comes from `results/<workflow>__<model>__<prompts>.jsonl`;
the results files refuse runs from changed code, so a mixed dataset can't happen silently.
