import type { WorkflowId } from "@/lib/study";

/* Hand-drawn layouts of the two LangGraph workflows (demo/lead_pipeline.py and
   demo/content_pipeline.py). Loops are drawn in the noise colour, because the revise loop
   is where most false alarms came from. */

type N = { id: string; x: number; y: number; label: string; human?: boolean; end?: boolean };
type E = { d: string; label?: string; lx?: number; ly?: number; loop?: boolean };
type T = { x: number; y: number; names: string[]; to: [number, number] };

const W = 120;
const H = 40;

const LAYOUT: Record<WorkflowId, { nodes: N[]; edges: E[]; tools: T[]; h: number }> = {
  lead: {
    h: 230,
    nodes: [
      { id: "qualify", x: 20, y: 70, label: "Rate the lead" },
      { id: "research", x: 175, y: 70, label: "Research" },
      { id: "draft", x: 330, y: 70, label: "Draft email" },
      { id: "approval", x: 485, y: 70, label: "Human approval", human: true },
      { id: "crm", x: 640, y: 70, label: "Write to CRM", end: true },
    ],
    edges: [
      { d: "M140 90 H175", label: "hot / warm", lx: 157, ly: 62 },
      { d: "M295 90 H330" },
      { d: "M450 90 H485" },
      { d: "M605 90 H640" },
      { d: "M80 110 V170 Q80 180 90 180 H690 Q700 180 700 170 V110", label: "cold: skip research", lx: 390, ly: 198 },
    ],
    tools: [{ x: 175, y: 0, names: ["lookup_company", "recent_news"], to: [235, 70] }],
  },
  content: {
    h: 215,
    nodes: [
      { id: "draft", x: 20, y: 90, label: "Draft post" },
      { id: "check", x: 175, y: 90, label: "Check rules" },
      { id: "approval", x: 330, y: 90, label: "Human approval", human: true },
      { id: "schedule", x: 485, y: 90, label: "Book a slot" },
      { id: "done", x: 640, y: 90, label: "Scheduled", end: true },
      { id: "reject", x: 370, y: 158, label: "Rejected", end: true },
    ],
    edges: [
      { d: "M140 110 H175" },
      { d: "M295 110 H330", label: "clean", lx: 312, ly: 84 },
      { d: "M450 110 H485" },
      { d: "M605 110 H640" },
      { d: "M210 130 V168 Q210 178 200 178 H90 Q80 178 80 168 V131", label: "revise, up to 2 times", lx: 145, ly: 198, loop: true },
      { d: "M265 130 V168 Q265 178 275 178 H370", label: "still broken", lx: 318, ly: 171 },
    ],
    tools: [
      { x: 20, y: 22, names: ["get_brand_guidelines", "get_product"], to: [80, 90] },
      { x: 485, y: 22, names: ["list_open_slots", "schedule_post"], to: [545, 90] },
    ],
  },
};

export function WorkflowDiagram({ wf }: { wf: WorkflowId }) {
  const L = LAYOUT[wf];
  return (
    <svg
      viewBox={`0 0 780 ${L.h}`}
      className="h-auto w-full"
      role="img"
      aria-label={
        wf === "lead"
          ? "Lead agent: rate the lead, research with two tools if hot or warm, draft an email, human approval, write to CRM. Cold leads skip research."
          : "Content agent: draft a post with two lookup tools, check rules, revise up to twice if broken, human approval, then book a slot with two tools. Posts still broken after revisions are rejected."
      }
    >
      <defs>
        <marker id={`arrow-${wf}`} viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto">
          <path d="M0 0 L8 4 L0 8 z" fill="var(--color-faint)" />
        </marker>
        <marker id={`arrow-loop-${wf}`} viewBox="0 0 8 8" refX="7" refY="4" markerWidth="7" markerHeight="7" orient="auto">
          <path d="M0 0 L8 4 L0 8 z" fill="var(--color-blue)" />
        </marker>
      </defs>

      {L.tools.map((t, i) => (
        <g key={i}>
          <path
            d={`M${t.to[0]} ${t.y + 40} V${t.to[1]}`}
            stroke="var(--color-faint)"
            strokeDasharray="2 3"
          />
          {t.names.map((n, j) => (
            <g key={n}>
              <rect x={t.x + j * 4} y={t.y + j * 22} width={n.length * 7.6 + 18} height={18} rx={3}
                fill="var(--color-ink)" stroke="var(--color-line)" />
              <text x={t.x + j * 4 + 9} y={t.y + j * 22 + 13} fontFamily="var(--font-mono)" fontSize="12" fill="var(--color-dim)">
                {n}
              </text>
            </g>
          ))}
        </g>
      ))}

      {L.edges.map((e, i) => (
        <g key={i}>
          <path
            d={e.d}
            fill="none"
            stroke={e.loop ? "var(--color-blue)" : "var(--color-faint)"}
            strokeWidth={e.loop ? 1.6 : 1.2}
            strokeDasharray={e.loop ? "5 4" : undefined}
            markerEnd={`url(#${e.loop ? "arrow-loop-" : "arrow-"}${wf})`}
          />
          {e.label && (
            <text x={e.lx} y={e.ly} textAnchor="middle" fontSize="12.5" fill={e.loop ? "var(--color-blue)" : "var(--color-dim)"} fontFamily="var(--font-sans)">
              {e.label}
            </text>
          )}
        </g>
      ))}

      {L.nodes.map((n) => (
        <g key={n.id}>
          <rect
            x={n.x} y={n.y} width={W} height={H} rx={6}
            fill={n.end ? "var(--color-ink)" : "var(--color-raised)"}
            stroke={n.human ? "var(--color-text)" : "var(--color-line)"}
            strokeDasharray={n.human ? "3 3" : undefined}
          />
          <text x={n.x + W / 2} y={n.y + 25} textAnchor="middle" fontSize="14" fill="var(--color-text)" fontFamily="var(--font-sans)">
            {n.label}
          </text>
        </g>
      ))}
    </svg>
  );
}
