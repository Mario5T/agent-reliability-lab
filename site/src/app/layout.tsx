import type { Metadata, Viewport } from "next";
import "@fontsource-variable/space-grotesk";
import "@fontsource-variable/inter";
import "@fontsource/jetbrains-mono/400.css";
import "@fontsource/jetbrains-mono/500.css";
import "./globals.css";

export const metadata: Metadata = {
  title: "Agent Reliability Lab: which agent tests can you trust?",
  description:
    "A 1,500-run study of eight regression-test styles for LLM agents: how often each fails when nothing changed, and how often it catches a real bug.",
  openGraph: {
    title: "Agent Reliability Lab",
    description:
      "Your agent passes its tests. Should you trust it? A 1,500-run study of regression tests for LLM agents.",
    type: "website",
  },
};

export const viewport: Viewport = { themeColor: "#0b0d0f" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
