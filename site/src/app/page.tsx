import { Nav } from "@/components/Nav";
import { Hero } from "@/components/Hero";
import { Findings } from "@/components/Findings";
import { Experiment } from "@/components/Experiment";
import { Results } from "@/components/Results";
import { Method } from "@/components/Method";
import { Explorer } from "@/components/Explorer";

export default function Page() {
  return (
    <>
      <a href="#findings" className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-3 focus:z-50 focus:rounded focus:bg-lime focus:px-3 focus:py-1.5 focus:text-ink">
        Skip to findings
      </a>
      <Nav />
      <main>
        <Hero />
        <Findings />
        <Experiment />
        <Results />
        <Method />
        <Explorer />
      </main>
    </>
  );
}
