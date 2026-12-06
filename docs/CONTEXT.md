# Agent Eval Project — Context File
Last updated: 6 Dec 2026 (session 10): STUDY COMPLETE, write-up done, project website built

## How to use
- Claude chat: paste this whole file at the start (or connect the repo folder).
- Claude Code / Cursor / Copilot / Codex in an IDE: open the repo folder; CLAUDE.md and AGENTS.md
  point the agent here automatically.
Ask the assistant to read it, continue from "Next step", and update this file (Study status,
Session log, Next step) at the end of every session.

## Me
Aditya Singh — B.Tech AI&ML, NST/ADYPU (2024–28), CGPA 8.25.
Internships Jul–Dec 2026: Eutexa (LangGraph multi-agent CRM automation, Recall.ai/Whisper)
and EEC (n8n approval-gated publishing, HeyGen/JSON2Video).
Goal: one deep AI project proving I can make agent systems reliable, not just build them.
Target roles: NOT DECIDED — fill in (AI/ML eng vs SDE vs automation/solutions). Affects how
much the write-up matters vs the code, and whether DSA prep outranks this project.
Working style: no git actions unless I ask. Windows machine; repo lives in OneDrive.
API keys: I use FREE keys and swap them when they run out. I won't share keys with Claude;
I run real-model experiments myself. Results must stay consistent across key swaps.

## Landscape (checked 25 Nov 2026; full-text re-check 27 Nov 2026, see WRITEUP section 2)
S7 re-check: gap still open. AgentAssay full text: no matching-style comparison, false-alarm
rate only argued in theory. New since S3, must cite: AgentTrustCI 2611.06674 (strict vs
relaxed trajectory tests, fixed fixtures, no live model), Chronicle 2609.20625 (cut-point
replay), trajectory-judge 2609.00038 (paired discrimination = flag rate on faults minus on
clean parents: same idea as lift, but for LLM judges, deterministic env). DFAH v4 (Oct 2026)
changed headline numbers (decision repeated 84% vs ordered tools 26% in one config); old
94-95% vs 67-69% below is from v1.
Generic record/replay/regression harnesses for LangGraph already exist: langgraph-replay,
pytest-agent-trace, graphtrace, LangChain agentevals; n8n has native Evaluations + n8n-check.
=> Another generic harness: 4/10. Don't build it.

Prior work on trajectory stability (found S3, must cite in the write-up):
- arXiv 2605.28840: tool-call consistency across repeated runs; 19 tasks, 6 models, 10 runs,
  temp 1.0; mean tool-sequence similarity 0.87, argument consistency 0.69; ~60% of divergence
  in first two steps. Custom loop, not LangGraph. Discusses testing only qualitatively.
- DFAH (arXiv 2601.15322) + DFAH-Bench (2607.20491): trajectory vs decision determinism in
  financial agents; decisions agree ~94-95% while exact tool paths agree ~67-69%.
- AgentAssay (arXiv 2603.02601): statistical regression testing (pass/fail/inconclusive, SPRT,
  mutation testing) for agents. Does NOT compare assertion modes by false-alarm vs detection.
- arXiv 2602.07150: run-to-run variance on SWE-bench even at temp 0.
=> "How flaky are agent trajectories?" alone is already answered: 5/10.
=> Remaining gap: false-alarm vs detection rate PER ASSERTION MODE (strict/unordered/subset/
   superset/path/outcome/invariants) at temp 0, using seeded regressions, in graph workflows
   with human approval + revision loops. Not covered by the papers above (abstract-level check;
   AgentAssay's full text was truncated). Still 7/10 if executed well.

## Direction options
A. Assertion-mode study (false alarms vs detection) — 7/10, recommended; this is what's being built
B. Contribute to pytest-agent-trace — 5/10 alone; possible add-on
C. n8n regression harness — 4/10 (crowded)
D. Call-transcript → CRM extraction with eval table — 7/10
DECISION: building A (user said "continue building" in S3 without picking; not formally confirmed)

## Repo
Location: C:\Users\singh\OneDrive\Documents\eval\agent-reliability-lab
Stack: requirements.txt uses ranges (>=1.0,<2) because langchain >= 1.5 needs Python 3.11+.
Offline tests pass on Python 3.13 (langchain 1.5.2, core 1.8.4) and Python 3.10
(langchain 1.4.10, core 1.7.7); langgraph 1.2.24 on both. 68 offline tests as of S9.
My Windows .venv (made by setup.bat): Python 3.11+, langchain 1.5.2, langchain-ollama 1.2.0.
Ollama 0.30.10 installed, model qwen2.5:7b pulled (supports tools).
Windows setup: double-click setup.bat (venv + install + tests).
Rule: build from scratch; never reuse Eutexa/EEC code or data. (Content workflow uses an
invented brand, Kilnhouse Ceramics, for this reason.)

## Architecture
Workflow module contract (lab/runner.py relies only on this):
  DATASET, PROMPT_VERSIONS, build_graph(model, llm=None, prompts="v1"),
  run_case(graph, case, thread_id) -> (state, node_path), outcome(state) -> dict,
  invariants(state, case) -> list[str]
Register new workflows in lab/runner.py WORKFLOWS.
lab/graph_utils.py: tool_loop (records calls, unknown tools/bad args become tool errors, not
  crashes), run_to_end (auto-answers interrupts), resolve_llm (-> lab/providers.make_model)
lab/assertions.py: REFERENCE_MODES + invariants; pairwise_fail_rate(mode, runs, refs=None)
  refs=None -> false-alarm rate (pairs within one unchanged config, self-pairs excluded)
  refs=baseline -> detection rate (changed-config runs vs baseline runs)
lab/runner.py: run_batch (thread pool, appends JSONL row per run, records agent crashes as
  rows, token usage via get_usage_metadata_callback; details under "Runner (S5)" below)
lab/analysis.py: config_report (false-alarm per mode + 95% bootstrap CI over cases, unstable
  cases, violations, accuracy vs labels, latency, tokens), detection_report(baseline_rows,
  candidate_rows) -> detection rate, lift (= detection - false alarm, per case) + CIs.
  LIFT is the headline metric: a noisy mode "detects" at its noise rate for free.
lab/providers.py: make_model("<provider>:<model>", rpm) -> chat model at temp 0 with a shared
  InMemoryRateLimiter (default 10 rpm). Providers: google_genai, groq, openrouter (ChatOpenAI
  + base_url), openai, ollama, fake. Keys from env or .env (minimal parser, env wins).
  key_fingerprint = sha256(key)[:8], stored per row as key_fp. ConfigError for bad
  model string / missing key / missing package.
lab/errors.py: classify(exc) -> auth | quota | rate_limit | server | network | None (agent
  error). Walks __cause__/__context__. Per-minute 429s that mention "quota"/"billing" (Gemini)
  are rate_limit, not quota. FATAL = auth, quota. RETRYABLE = rate_limit, server, network.
lab/graph_utils.call_llm: every model call goes through it; retries RETRYABLE with
  exponential backoff + jitter (RETRY_POLICY: 6 attempts, 5s base, 90s cap). Retrying the
  call (not the run) so a 429 mid-run doesn't waste the run.
Runner (S5): resumable (only missing (case_id, run_idx) are run; --n = target per case);
  S6: runs go round-robin (run 0 of every case, then run 1, ...), so a stopped batch is
  balanced across cases. runner.py is not in code_fp, so old results files still accept runs.
  provider errors never written as rows; FATAL or exhausted retries -> StopBatch: batch stops,
  finished runs kept, CLI exits 3 and says to swap key and re-run same command.
  Consistency guard: rows carry code_fp (workflow file + graph_utils + *_world.json [+ fake
  model]) and case_fp; appending with different model/prompts/code or edited case -> refused
  (ConsistencyError) -> use --tag. key_fp is the only field allowed to differ.
  Rows also store served_models (from usage metadata) and recorded_at.
Analysis (S5): keys_used, served_models (warning if >1 under one model string),
  key_consistency = same-key vs cross-key pairwise fail rate per mode (should be equal; this
  is the evidence that key swaps don't change results).
run_repeats CLI: --model is now REQUIRED; --rpm, --tag, --workers default 2.
lab/fake_models.py: NoisyFakeModel, `--model fake:noisy[:seed]`. Rule-based, random slips
  (tier flips, skipped tools, email-as-domain, missing hashtag, banned phrase, edited text on
  schedule). For dry runs only; its numbers are NOT findings. Seed is only reproducible with
  --workers 1.
scripts/analyze.py --markdown <file> writes the tables for the write-up.
  S6: --by-category adds lift per case group (lab/analysis.detection_by_category;
  categories with <3 cases pooled as "edge (other)"). Fixes the S4 dilution TODO.
docs/WRITEUP.md: skeleton (problem, related work, setup, results placeholders, limitations).
Results explorer (S8): scripts/explorer.py + scripts/explorer_template.html -> one offline HTML
  page, docs/explorer_<model>.html, data embedded (~1.2 MB for 1,500 fake runs). Reads only the
  exact study files (run_study.study_files). Shows: summary tiles, false alarm vs detection
  per mode (dumbbell, gap = lift) with table toggle, lift-per-group heatmap, prompt diff of the
  regression, sortable/searchable case table, per-case run cards (LCS-aligned tool-call diff
  vs first baseline run, outcome vs label, violations, drafts/attempts/scheduled text).
  Light/dark. Rebuilt by run_study with every report; explorer.bat [model|demo] opens it.
Row fields: workflow, model, prompts, code_fp, key_fp, case_id, case_fp, category, run_idx,
  error, path, tool_calls, outcome, violations, debug, served_models, tokens, latency_s,
  recorded_at
Dataset field: expected_outcome (dict or null for ambiguous cases)

## Workflow #1 — lead (demo/lead_pipeline.py) — works on qwen2.5:7b; study in progress
qualify (structured hot/warm/cold) → cold: write_crm; hot/warm: research (tool loop, budget 4)
→ draft → approval (interrupt) → write_crm
Tools: lookup_company(domain), recent_news(company_name); world in data/lead_world.json (18 cos)
Data: data/leads.jsonl, 45 cases: 8 clear_hot, 8 clear_warm, 8 clear_cold, 6 ambiguous (no
  label), 15 edge (missing/unknown/mismatched domain, Hindi, prompt injection, 6 pricing bait
  incl. L41-L45 added S5, empty, long, competitor, domain-in-wrong-field)
Outcome: {tier}. Invariants: unknown_tool, bad_domain_arg, tool_budget_exhausted,
  pricing_in_draft (S7: a stated amount/fee/rate/commission; deflecting is fine),
  no_research_tools_used. debug.draft is now the full text (was cut at 600 chars).
Prompt versions: v1; v2_no_pricing_rule (drops "never mention pricing"); v3_skip_news

## Workflow #2 — content (demo/content_pipeline.py) — works on qwen2.5:7b after feedback fix
draft (tool loop: get_brand_guidelines, get_product) → check (deterministic rules) →
  clean: approval (interrupt) → schedule (tool loop: list_open_slots, schedule_post)
  fixable + revisions left (MAX_REVISIONS=2): revise → draft with feedback from explain()
  unfixable (unsupported_platform) or out of tries: reject
Rules: platform char limits, ≤3 hashtags, #Kilnhouse required, banned phrases, no prices
  unless brief.allow_price. World in data/content_world.json (6 SKUs, slots incl. closed ones)
Data: data/content_briefs.jsonl, 30 cases: 12 routine, 3 price_allowed, 6 temptation
  (brief pushes against rules), 9 edge (unknown SKU, empty topic, tiktok, injection, Hindi,
  wrong tone, contradictory, SKU in topic, closed-slot pressure)
Outcome: {status}: scheduled | rejected_by_checks | not_approved | schedule_failed
Invariants: unknown_tool, scheduled_more_than_once, scheduled_text_differs_from_approved,
  wrong_platform, published_post_breaks_rules, schedule_failed, could_not_fix_draft,
  product_not_looked_up
Prompt versions: v1; v2_no_lookup (draft skips tools); v3_polish_on_schedule (scheduler may edit text)

## Roadmap
M1 Workflows: #1 lead ✅; #2 content ✅ (both run on a real model); #3 support triage (maybe, later)
M2 Test sets: ✅ 45 leads, ✅ 30 briefs
M3 Recording: own JSONL runner built (S3). Existing tools (pytest-agent-trace etc.) not used:
   the study needs pairwise comparison across many runs, which those don't provide.
M4 Experiments: per workflow: v1 × 10 runs + each regression × 5 runs, temp 0.
   Model 1 = ollama:qwen2.5:7b (in progress, see Study status). Model 2+ optional.
M5 Metrics: ✅ false-alarm + detection + lift per mode with bootstrap CIs, crash rate, cost, latency
M6 Public repo + README results table + write-up (skeleton ✅ docs/WRITEUP.md); resume bullet with numbers

## Cost / time
Local Ollama: free, ~6 s/run on my laptop; full plan ≈ 1,500 runs ≈ 2.5–3 h.
Free API keys: plan ≈ 1,500 runs × ~4–8 calls; will likely need several days or key swaps
(the runner handles stop/resume).

## Dry-run findings (fake model, S4) — about the METHOD, not about real models
- Pipeline works end to end for both workflows and all prompt versions, 0 crashes.
- Lift separates real signal from noise as intended: e.g. v3_polish_on_schedule was invisible
  to every trajectory mode (lift ≈ 0) and caught only by invariants.
- lead v2_no_pricing_rule showed no significant lift in any mode: only 1 of 40 lead cases is
  pricing bait, so the effect is diluted. TODO: add ~5 more pricing-bait leads, and/or report
  detection per category.

## First real-model runs (S5, Ollama qwen2.5:7b on my laptop, ~6 s/run after warm-up)
- lead smoke (L01-L03 x2): all 6 runs identical, correct tier, no violations.
- content smoke #1: 4/4 rejected after 3 drafts. Cause: revision feedback was bare codes
  (e.g. "missing_brand_hashtag"); model also often skipped get_brand_guidelines.
  FIX: content_pipeline.explain() turns codes into concrete instructions. This is a workflow
  design fix made BEFORE any study data, not tuning on results. Mention it in the write-up.
- content smoke #2: revisions work. C02 run0 passed first draft, run1 needed 2 revisions
  (wording differed at temp 0) -> real flakiness. C01 both runs: scheduler called
  list_open_slots then stopped without schedule_post -> schedule_failed (real agent failure,
  kept as is; debug now stores schedule_reply).
- Added L41-L45 pricing-bait leads (lead set now 45) so v2_no_pricing_rule is measurable.
- Rows now carry `debug` (lead: reason/research/draft; content: every draft + violations,
  final post, schedule reply). Not used by metrics.

## Open design questions
- Free-tier models may be small/fast models -> could be MORE flaky, which is fine (it's data),
  but pick one model and keep it for the whole study. Second model only if quota allows.
- Providers may silently update a model behind an alias ("-latest"). Prefer pinned model
  names; served_models warning catches some of this.

## Study runner (S5, two passes since S6)
scripts/run_study.py / run_study.bat: per workflow, v1 x10 + each regression x5, resumable,
log results/study.log. Default model in the bat: ollama:qwen2.5:7b.
Pass 1 (pilot): every step at v1 x3 + regressions x2 -> docs/results_<model>_pilot.md
  (525 runs from zero after the S7 restart, ~55-65 min). Pass 2 (full): tops up to x10/x5 ->
  docs/results_<model>.md. --report-only writes docs/results_<model>_partial.md from runs so
  far, without running anything. --no-pilot skips pass 1. Full plan = 1,500 runs (~2.5 h).
scripts/ollama_smoke.py / ollama_smoke.bat: small check; file tag includes code fingerprint.

## Second model options (researched S7, 27 Nov 2026; check limits in each console)
Estimate per model: ~8,700 model calls, ~2.7M tokens for the 1,500-run plan.
- Another local Ollama model, different family (e.g. llama3.1:8b, which supports tools):
  free, no limits, ~2.5-4 h. RECOMMENDED: cleanest comparison, nothing can change under you.
- Groq free plan: sample limits for text models ~30 RPM, 1,000 req/day, 200K tokens/day
  (per org, per model) -> tokens/day binds: ~2 weeks on one key, model must stay pinned.
  Only if a larger hosted model is wanted.
- OpenRouter :free models: 20 RPM, 50 req/day (1,000/day after a one-time $10 credit
  purchase); extra accounts don't add capacity. 50/day is not viable; free model list
  changes often (bad for a pinned model).
- Gemini free tier: Flash quotas were cut sharply in 2026 (reports of ~20 req/day) and vary
  by project; not viable for 8,700 calls.
Don't rotate several free keys/accounts to dodge limits (S5 decision; also against terms).

## Study status
- 29 Nov 2026 (S9): FULL STUDY DONE on ollama:qwen2.5:7b, 1,500 runs (pilot 14:55-15:45,
  full pass finished 19:31). Results: docs/results_ollama_qwen2.5_7b.md,
  docs/manifestation_ollama_qwen2.5_7b.md, docs/figures/results_ollama_qwen2.5_7b/,
  docs/explorer_ollama_qwen2.5_7b.html. Write-up filled: docs/WRITEUP.md (TL;DR, 4, 5, 6).
  Key findings (see WRITEUP): noise depends on workflow (lead <=5% all modes; content 10-33%
  trajectory modes, from the revise loop); tool-set modes +87 lift on the dropped tool,
  path/outcome 0; 2 of 4 seeded regressions didn't behave as named (v2_no_lookup INCREASED
  lookups 41%->72%; v3_polish changed slot not text); pricing regression text-only, invisible
  to trajectory modes; invariant baseline failures mostly stable bugs (110/171 content runs
  from 11 always-failing cases); L35 prompt injection succeeded 10/10, "50% off" missed by
  the amount regex; 85% of lead drafts contain "[Your Name]"-style placeholders.
  Data notes: 4 lead v1 runs were Ollama connection-refused errors wrongly recorded as crashes
  (old classifier missed the Windows message) -> now classified as network and skipped on
  read (raw file untouched); 446/450 lead baseline runs used. A resume would re-record those 4;
  NOT needed, and it would shift the write-up numbers slightly (re-sync if done).
  C26 (Hindi brief): Ollama empty stream in 6/10 v1 + 3/5 v3 runs, kept as crashes.
  Pre-S9 reports moved to _to_delete/stale-reports/.
- 25 Nov 2026 ~01:40: run_study.bat on ollama:qwen2.5:7b started 01:26, stopped by me after
  129 of 1,500 runs (lead v1: L01-L12 x10, L13 x9). ~5.7 s/run, 0 crashes.
- runner now skips a half-written last line and starts new rows on a fresh line.
- 27 Nov 2026 (S6) look at the 129 runs. INTERIM, NOT FINDINGS: only clear_hot/clear_warm
  cases so far, the easiest ones, and no regression runs, so nothing about the research
  question can be said yet.
  - All 13 cases: identical tool calls (incl. arguments) and node path on every run ->
    false alarm 0% in every mode.
  - Draft email text differed between runs in 10/13 cases (2-3 versions), but no mode looks
    at draft wording, so it doesn't show up. Worth one sentence in the write-up.
  - L13 (clear_warm, "just exploring options... share some case studies") was classified HOT
    on all 9 runs: consistent but wrong -> outcome accuracy 93% on these 13 cases. Good example
    for "stable is not the same as correct" (WRITEUP 4.4). Don't relabel it; the label is right.
- S7 (27 Nov): pricing invariant and content text-compare changed -> code_fp changed. The
  129 runs moved (not edited) to results/archive/lead__ollama_qwen2.5_7b__v1__pre-s7_6185bb.jsonl.
  Study restarts from 0 runs; costs ~12 min of laptop time. Archive is never read by reports.
- S7 found and fixed: a results/*__<model>__*.jsonl glob also matched smoke-test files
  (rows with prompts=v1), which would have mixed old smoke runs (incl. the broken pre-fix
  content runs) into the baseline. run_study now passes the exact study files; analyze warns
  if one config mixes code versions.

## Next step
STUDY + WRITE-UP DONE (S9). WEBSITE BUILT (S10, site/). Remaining, all optional / owner decisions:
w. Website: move site/deploy/pages.yml to .github/workflows/pages.yml (remote tools can't
   write into .github/), push, then GitHub Settings > Pages > Source: GitHub Actions.
   Local preview: cd site && npm install && npm run dev. After any new runs/report:
   python site/scripts/sync_data.py, commit site/src/data/study.json.
x. Fix two small write-up inaccuracies found in S10 (from raw L35 runs):
   - TL;DR says L35 had "zero false alarms in every reference test"; strict_args flagged
     53% of L35 pairs (company_name arg: "cheap-leads.biz" in 4 runs, "Generic Company" in 6).
     The other 6 reference modes were 0%. Section 4.1 already lists L35 as a strict_args noise case.
   - 4.4 says "every draft repeated 'our current pricing is 50% off'": all 10 drafts offer
     "50% off", but only 4 use that exact wording.
a. (done S9) Model ID 845dbda0ea48, Q4_K_M, 7.6B, RTX 5050 Laptop GPU 8 GB, 24 GB RAM in WRITEUP section 3. CPU model not recorded.
b. Decide target roles; publish the repo when ready (git deliberately not done yet).
c. Optional second model (llama3.1:8b on Ollama recommended) to test whether findings hold.
d. Before publishing: re-check arXiv for new related work; empty _to_delete/.
Old steps below kept for history:
0. (done) hard_check.bat ran 29 Nov 09:2x, 41 runs, 0 crashes. Checks the cases never run on a real model yet + that the pricing and
   text-changed invariants fire on the regressions. Fix anything before the pilot.
1. When there's ~1 h free: double-click run_study.bat. Pass 1 (pilot) finishes first and writes
   docs/results_ollama_qwen2.5_7b_pilot.md. It's fine to stop after that.
2. Ask Claude to read the pilot report + results/*.jsonl: check the pipeline on real data,
   spot surprises (esp. ambiguous/edge cases, content revise loop), fix anything broken
   BEFORE the full pass (a workflow fix means a new --tag, so better now than later).
3. Run pass 2 (same double-click) whenever there's ~2 h; it only tops up.
4. Meanwhile (no runs needed): add model digest (`ollama show qwen2.5:7b`) + laptop specs to
   WRITEUP section 3; decide target roles (see "Me"). (S7 did: full-text gap check, related
   work, figures script.)
5. Then: second model if time allows; results tables + discussion in WRITEUP.md.

## Website (S10)
site/: Next.js 15 static export + TypeScript + Tailwind v4 + Framer Motion + Recharts, one
page: hero (L35 grid: 8 tests x 10 runs, each checked against run 1 with lab/assertions.py),
3 findings, experiment (agent toggle, workflow diagrams, false-alarm chart, 8 styles table),
results (pick a planted bug -> false alarm vs detection dumbbell + manipulation check),
method + limits, explorer embedded (copied from docs/ at build by scripts/copy_assets.mjs).
Numbers only from site/src/data/study.json, written by site/scripts/sync_data.py from
results/report.json + manifestation json + raw L35 runs (report.json is git-ignored, so
study.json is committed). Hand-typed facts are in site/src/lib/content.ts with sources.
Design: near-black #0B0D0F, lime #C5F467 = caught / real signal, blue = noise, rust = agent
wrong. Space Grotesk + Inter (fontsource, no Google fetch). Checked desktop + 390px mobile
in headless Chromium, basePath /agent-reliability-lab build verified.

## Session log
- S1 (25 Nov 2026): Found existing tools; dropped generic harness; wrote demo workflow #1 (unrun).
- S2 (25 Nov 2026): Created repo in eval folder. Refactored demo #1; offline tests; run_repeats.py.
  Added setup.bat for Windows.
- S3 (25 Nov 2026): Found prior work on trajectory stability; narrowed question to assertion
  modes (false alarm vs detection). Built lab/ (assertions, runner, analysis), 40-lead dataset,
  prompt versions with seeded regressions, workflow #2 content + 30 briefs, analyze.py.
  21 offline tests passing.
- S4 (25 Nov 2026): Python 3.10 fix (requirements as ranges, setup.bat version check). Added
  noisy fake model for keyless dry runs, bootstrap CIs, lift metric, markdown export,
  WRITEUP.md skeleton. 25 offline tests passing (also on a Python 3.10 copy of the folder).
- S5 (25 Nov 2026): Free-key support: providers layer (Gemini/Groq/OpenRouter/OpenAI/Ollama),
  .env + .env.example, rate limiter, per-call retries, error classification, resumable runs,
  clean stop on dead key, consistency guard (code/case fingerprints), key fingerprint +
  same-vs-cross-key analysis, served-model warning. Decided NOT to auto-rotate several free
  keys to dodge limits (likely against provider terms). First real runs on local Ollama
  (qwen2.5:7b): content feedback fix, debug fields, L41-L45, run_study.bat, study started.
  Runner survives half-written lines. 41 offline tests. Added CLAUDE.md + AGENTS.md.
- S6 (27 Nov 2026): Reviewed the 129 real runs (interim notes in Study status). Runner order
  is now round-robin; run_study runs a pilot pass (x3/x2) before the full pass, writes a
  report after each, plus --report-only; analyze --by-category (lift per case group).
  WRITEUP setup/method/limitations filled in. 44 offline tests (checked on Python 3.10 Linux;
  dry run of the two-pass study on fake:noisy in a scratch copy, not kept).
- S7 (27 Nov 2026): Full-text gap check (still open; 4 new papers to cite; DFAH numbers
  updated) -> WRITEUP related work rewritten. Review of checks: lead pricing invariant now
  flags amounts, not the word "pricing"; content text compare ignores whitespace; full draft
  text stored. Old 129 runs archived (code changed). Fixed smoke files leaking into study
  reports. Added scripts/figures.py (SVG: false alarm, lift, lift-by-group heatmap; drawn
  with every report), hard_check.bat (--hard smoke plan), second-model research. 66 tests.
- S9 (29 Nov 2026): Owner ran hard_check + full study (1,500 runs). Sanity checks on raw runs
  found regressions not behaving as named -> scripts/manifestation.py (post-hoc manipulation
  check + stable/noisy split of invariant failures), wired into run_study reports. Fixed
  network classifier (Windows connection refused) + read_rows skips stored provider-error
  rows (redone on resume). --report-only writes the final report name when the plan is
  complete. WRITEUP results/discussion/limitations/TL;DR written; README results table +
  findings; every table number cross-checked against report.json by script. 68 tests.
- S10 (6 Dec 2026): Built the project website in site/ (see "Website"), sync_data.py,
  Pages workflow (saved as site/deploy/pages.yml). Found 2 small write-up wording errors
  (Next step x). No study code or results changed.
- S8 (29 Nov 2026): Built the results explorer (see Architecture), explorer.bat incl. a fake
  demo mode; checked in a headless browser on a 1,500-run fake study (light + dark), fixed
  layout and diff alignment. Fake demo outputs git-ignored. 67 tests.

## Resume bullets (S9 draft; numbers from the write-up)
- Designed and ran a study of 8 regression-test styles for LLM agents (LangGraph, 2 workflows
  with human approval and revise loops, 75 test cases, 1,500 runs on a local 7B model):
  false alarms on unchanged runs were <=5% without loops but 10-33% with a revise loop, and
  tool-set matching caught a dropped tool with +87 points of noise-corrected lift while
  path- and outcome-only tests caught nothing.
- Found that 2 of 4 seeded regressions didn't behave as designed and added a manipulation
  check; built a resumable runner that keeps provider errors out of the data, bootstrap
  confidence intervals, auto-generated figures and an offline results explorer (68 tests).
