# Instructions for AI coding agents (Cursor, Copilot, Codex, Claude Code, ...)

**If `docs/CONTEXT.md` exists locally (it is git-ignored), read it first.** It holds the project goal, design decisions, current study
status and the next step. Continue from its "Next step" section.

At the end of every session, update `docs/CONTEXT.md`: "Study status", "Next step", and one
line in "Session log". Keep it the single source of truth.

## Rules
- Don't run git commands (commit, push, init) unless the owner asks.
- Never put API keys anywhere except `.env` (git-ignored). Never print or log a key.
- Never reuse code or data from the owner's internships (Eutexa, EEC). Build from scratch.
- Don't edit `results/*.jsonl` by hand. They are the study's raw data. Runs recorded with
  older code are moved (not edited) to `results/archive/`, which analysis globs don't reach.
- Changing a workflow file (`demo/*.py`), `lab/graph_utils.py`, `data/*_world.json` or an
  existing test case changes the code/case fingerprint. The runner then refuses to add runs
  to old results files: use `--tag` for new files and say so in CONTEXT.md.
- Results from `--model fake:noisy` are never findings; don't report them as such.
- Every number in docs/WRITEUP.md and the README results table comes from the generated
  reports (docs/results_<model>.md, docs/manifestation_<model>.md). If runs are added, re-sync
  those numbers.
- Run `python -m pytest -q` (offline, no key) after any code change.
- Explorer page (scripts/explorer_template.html): insert model output with textContent only,
  never innerHTML; the data blob is escaped so model text can't close the <script> tag.

## Quick commands (Windows, inside the repo, after `setup.bat`)
```
.venv\Scripts\activate
python -m pytest -q
python -m scripts.run_study --model ollama:qwen2.5:7b        # or double-click run_study.bat
python -m scripts.run_study --model ollama:qwen2.5:7b --report-only   # tables from runs so far
python -m scripts.explorer --model ollama:qwen2.5:7b    # results explorer page (or explorer.bat)
# (don't glob results/*__<model>__*.jsonl: that also matches smoke-test files)
```
