"use client";

/** A row of mutually exclusive buttons (radio group semantics, arrow keys move). */
export function Segmented<T extends string>({
  label,
  value,
  onChange,
  options,
  wrap = false,
}: {
  label: string;
  value: T;
  onChange: (v: T) => void;
  options: { value: T; label: React.ReactNode }[];
  wrap?: boolean;
}) {
  const idx = options.findIndex((o) => o.value === value);
  return (
    <div
      role="radiogroup"
      aria-label={label}
      className={`inline-flex ${wrap ? "flex-wrap" : ""} gap-1 justify-self-start rounded-[var(--radius-panel)] border border-line bg-panel p-1 lg:justify-self-end`}
      onKeyDown={(e) => {
        if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
        e.preventDefault();
        const next = (idx + (e.key === "ArrowRight" ? 1 : options.length - 1)) % options.length;
        onChange(options[next].value);
        (e.currentTarget.children[next] as HTMLElement | undefined)?.focus();
      }}
    >
      {options.map((o) => {
        const on = o.value === value;
        return (
          <button
            key={o.value}
            type="button"
            role="radio"
            aria-checked={on}
            tabIndex={on ? 0 : -1}
            onClick={() => onChange(o.value)}
            className={
              "rounded-[var(--radius-control)] px-4 py-2 text-left text-[15px] transition-colors " +
              (on ? "bg-text text-ink" : "text-dim hover:bg-raised hover:text-text")
            }
          >
            {o.label}
          </button>
        );
      })}
    </div>
  );
}
