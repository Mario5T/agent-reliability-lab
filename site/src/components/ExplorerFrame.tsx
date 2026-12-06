"use client";

/** The study's own explorer page, opened in dark mode to match this site.
 *  Same origin, so the frame's theme can be set directly; its own toggle still works. */
export function ExplorerFrame({ src }: { src: string }) {
  return (
    <iframe
      src={src}
      title="Results explorer: every run of the study"
      loading="lazy"
      className="block h-[640px] w-full bg-ink"
      onLoad={(e) => {
        try {
          e.currentTarget.contentDocument?.documentElement.setAttribute("data-theme", "dark");
        } catch {
          /* cross-origin in some setups: keep the explorer's own theme */
        }
      }}
    />
  );
}
