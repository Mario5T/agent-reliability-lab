# Project website

A one-page site that explains the study to people who won't clone the repo: the research
question, the three main findings, interactive charts of the real results, the method, the
limits, and the results explorer embedded at the end.

Next.js (static export) + TypeScript + Tailwind CSS + Framer Motion + Recharts. No backend.

## Run it locally
Needs Node.js 20 or newer.

```
cd site
npm install
npm run dev        # http://localhost:3000
```

`npm run dev` and `npm run build` first copy `docs/explorer_<model>.html` and
`docs/figures/results_<model>/` into `public/`, so the site serves the explorer as-is.

## Where the numbers come from
Every number on the page is read from `src/data/study.json`. That file is written by
`scripts/sync_data.py` from `results/report.json` and `results/manifestation_<model>.json`
(made by `run_study`), plus the raw runs of the hero case (L35), checked with
`lab/assertions.py`. Nothing is typed in by hand except a few facts the reports don't carry
as fields; those are in `src/lib/content.ts` with the write-up section they come from.

After adding runs or re-running the report, from the repo root:

```
python site/scripts/sync_data.py
```

`results/report.json` is git-ignored, so commit the regenerated `study.json`.

## Publish on GitHub Pages
1. Move `site/deploy/pages.yml` to `.github/workflows/pages.yml` (it had to be saved
   outside `.github/`; the folder is created already).
2. Push the repo to GitHub.
3. On GitHub: Settings > Pages > Build and deployment > Source: **GitHub Actions**.
4. The workflow builds `site/` on every push to `main` that touches the site, the explorer
   or the figures. The site appears at `https://<user>.github.io/<repo>/`.
