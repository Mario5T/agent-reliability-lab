import { AUTHOR, REPO_URL, WRITEUP_URL } from "@/lib/content";
import { study } from "@/lib/study";
import { ExplorerFrame } from "./ExplorerFrame";

const BASE = process.env.NEXT_PUBLIC_BASE_PATH || "";
const EXPLORER = `${BASE}/explorer/`;

export function Explorer() {
  return (
    <section id="explorer">
      <div className="mx-auto max-w-[1200px] px-5 py-20 sm:px-8 lg:py-28">
        <div className="grid gap-6 lg:grid-cols-[minmax(0,6fr)_minmax(0,5fr)] lg:items-end lg:gap-16">
          <div>
            <h2 className="t-h2 max-w-[18ch]">Don’t take the numbers on trust</h2>
            <p className="t-lede mt-4 max-w-[58ch]">
              Every one of the {study.total_runs.toLocaleString("en-US")} analysed runs is in the
              results explorer: tool calls lined up against the recorded run, the agent’s answer
              against the correct one, rule breaks, and every draft. It is one offline page,
              generated from the raw run files.
            </p>
          </div>
          <div className="flex flex-wrap gap-3 lg:justify-end">
            <a
              href={EXPLORER}
              className="rounded-[var(--radius-control)] bg-lime px-5 py-2.5 font-medium text-ink transition-[filter] hover:brightness-110"
            >
              Open the results explorer
            </a>
            <a
              href={WRITEUP_URL}
              className="rounded-[var(--radius-control)] border border-line px-5 py-2.5 text-text transition-colors hover:border-dim"
            >
              Read the full write-up ↗
            </a>
          </div>
        </div>

        <div className="mt-10 overflow-hidden rounded-[var(--radius-panel)] border border-line bg-panel">
          <div className="flex items-center gap-3 border-b border-line px-4 py-2.5">
            <span className="flex gap-1.5" aria-hidden="true">
              <span className="h-2.5 w-2.5 rounded-full bg-line" />
              <span className="h-2.5 w-2.5 rounded-full bg-line" />
              <span className="h-2.5 w-2.5 rounded-full bg-line" />
            </span>
            <span className="t-code truncate text-[12px] text-faint">docs/explorer_ollama_qwen2.5_7b.html</span>
            <a href={EXPLORER} className="ml-auto t-small text-dim hover:text-text">
              Full screen
            </a>
          </div>
          <ExplorerFrame src={EXPLORER} />
        </div>
      </div>

      <footer className="border-t border-line">
        <div className="mx-auto flex max-w-[1200px] flex-col gap-4 px-5 py-10 sm:flex-row sm:items-center sm:px-8">
          <p className="text-text">
            Designed, run and written up by <span className="font-medium">{AUTHOR}</span>
          </p>
          <ul className="flex flex-wrap gap-x-6 gap-y-2 t-small text-dim sm:ml-auto">
            <li><a className="hover:text-text" href={REPO_URL}>Source code ↗</a></li>
            <li><a className="hover:text-text" href={WRITEUP_URL}>Write-up ↗</a></li>
            <li><a className="hover:text-text" href={EXPLORER}>Results explorer</a></li>
          </ul>
        </div>
      </footer>
    </section>
  );
}
