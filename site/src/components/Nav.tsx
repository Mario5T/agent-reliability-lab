"use client";
import { useEffect, useState } from "react";
import { REPO_URL } from "@/lib/content";

const LINKS = [
  { href: "#findings", label: "Findings" },
  { href: "#experiment", label: "Experiment" },
  { href: "#results", label: "Results" },
  { href: "#method", label: "Method" },
  { href: "#explorer", label: "Explorer" },
];

export function Nav() {
  const [active, setActive] = useState<string>("");

  useEffect(() => {
    const ids = LINKS.map((l) => l.href.slice(1));
    const obs = new IntersectionObserver(
      (entries) => {
        for (const e of entries) if (e.isIntersecting) setActive(e.target.id);
      },
      { rootMargin: "-45% 0px -50% 0px" },
    );
    ids.forEach((id) => {
      const el = document.getElementById(id);
      if (el) obs.observe(el);
    });
    return () => obs.disconnect();
  }, []);

  return (
    <header className="sticky top-0 z-40 border-b border-line/70 bg-ink/85 backdrop-blur-md">
      <nav
        aria-label="Sections"
        className="mx-auto flex h-14 max-w-[1200px] items-center gap-6 px-5 sm:px-8"
      >
        <a href="#top" className="flex items-center gap-2.5 font-display text-[15px] font-semibold tracking-[-0.01em]">
          <Mark />
          Agent Reliability Lab
        </a>
        <ul className="ml-auto hidden items-center gap-1 md:flex">
          {LINKS.map((l) => (
            <li key={l.href}>
              <a
                href={l.href}
                aria-current={active === l.href.slice(1) ? "true" : undefined}
                className="rounded-[var(--radius-control)] px-3 py-1.5 text-[14px] text-dim transition-colors hover:text-text aria-[current=true]:text-lime"
              >
                {l.label}
              </a>
            </li>
          ))}
        </ul>
        <a
          href={REPO_URL}
          className="ml-auto rounded-[var(--radius-control)] border border-line px-3 py-1.5 text-[14px] text-text transition-colors hover:border-dim md:ml-2"
        >
          GitHub ↗
        </a>
      </nav>
    </header>
  );
}

/** A small mark: one recorded run (outline) and one re-run that drifts from it. */
function Mark() {
  return (
    <svg width="20" height="20" viewBox="0 0 20 20" aria-hidden="true">
      <path d="M2 14 L7 9 L12 11 L18 4" fill="none" stroke="var(--color-faint)" strokeWidth="1.6" />
      <path d="M2 16 L7 11 L12 14 L18 8" fill="none" stroke="var(--color-lime)" strokeWidth="1.6" />
    </svg>
  );
}
