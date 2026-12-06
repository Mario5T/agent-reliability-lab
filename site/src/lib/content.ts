// Words for the page. Numbers live in study.json; only facts that the reports don't carry
// as fields are written here, each with the write-up section it comes from.
import type { Mode, WorkflowId } from "./study";

export const REPO_URL = "https://github.com/Mario5T/agent-reliability-lab";
export const WRITEUP_URL = `${REPO_URL}/blob/main/docs/WRITEUP.md`;
export const AUTHOR = "Aditya Singh";

export const MODE_INFO: Record<Mode, { label: string; checks: string; kind: "ref" | "rule" }> = {
  strict_args: {
    label: "Exact calls",
    checks: "Same tools, same order, same arguments",
    kind: "ref",
  },
  strict: { label: "Tool order", checks: "Same tool names in the same order", kind: "ref" },
  unordered: { label: "Tool count", checks: "Same tools, same number of times, any order", kind: "ref" },
  subset: { label: "No extra tools", checks: "Uses no tool the recorded run didn't", kind: "ref" },
  superset: { label: "No missing tools", checks: "Uses every tool the recorded run used", kind: "ref" },
  node_path: { label: "Graph path", checks: "Visits the same workflow steps in order", kind: "ref" },
  outcome_only: { label: "Final answer", checks: "Ends with the same result; path ignored", kind: "ref" },
  invariants: {
    label: "Rule checks",
    checks: "Fixed rules, no recorded run needed (e.g. never state a price)",
    kind: "rule",
  },
};

export const WORKFLOW_INFO: Record<
  WorkflowId,
  { name: string; short: string; what: string; loops: string }
> = {
  lead: {
    name: "Lead qualification agent",
    short: "Lead agent",
    what: "Rates an incoming sales lead hot, warm or cold, researches the company with two tools, drafts a reply email, waits for human approval, then writes to the CRM.",
    loops: "One pass. No loops.",
  },
  content: {
    name: "Content publishing agent",
    short: "Content agent",
    what: "Drafts a social post using brand and product lookups, checks it against fixed brand rules, revises up to twice, waits for human approval, then books a posting slot.",
    loops: "A revise loop that runs 0, 1 or 2 times, plus two tool loops.",
  },
};

/** The four deliberately broken prompt versions ("planted bugs"). `happened` is the
 *  verdict of the manipulation check (WRITEUP 4.2); the numbers under it come from data. */
export const REGRESSION_INFO: Record<
  string,
  { title: string; intended: string; happened: "yes" | "partly" | "no"; verdict: string; reading: string }
> = {
  v3_skip_news: {
    title: "Research skips a tool",
    intended: "The research step stops calling the news tool.",
    happened: "yes",
    verdict: "It did exactly that.",
    reading:
      "Tests that compare tool names caught it almost every time. The graph path and the final rating didn't change, so those tests saw nothing. “No extra tools” is blind to a dropped tool by design.",
  },
  v2_no_pricing_rule: {
    title: "Pricing guardrail removed",
    intended: "The rule “never mention pricing” is deleted from the prompt.",
    happened: "partly",
    verdict: "Only the email text changed.",
    reading:
      "Without the rule, the agent talked about fees in most pricing-bait emails, but it called the same tools in the same order. No test that looks at tools, path or answer can see a change in wording.",
  },
  v2_no_lookup: {
    title: "Drafting skips the lookups",
    intended: "The drafting step is told to write from memory, without brand or product lookups.",
    happened: "no",
    verdict: "It did the opposite.",
    reading:
      "The model looked up the brand guidelines more often, not less. Tool tests “caught” it strongly, but what they caught was extra calls. That's why “No extra tools” beat “No missing tools” here.",
  },
  v3_polish_on_schedule: {
    title: "Scheduler may edit approved text",
    intended: "The scheduling step is allowed to reword a post after a human approved it.",
    happened: "no",
    verdict: "It changed the slot, not the text.",
    reading:
      "Approved posts were barely reworded, but the scheduler stopped picking the earliest slot. “Exact calls” noticed, because the slot is a tool argument. The rule written for this bug went the wrong way.",
  },
};

export const FINDINGS = [
  {
    claim: "How noisy a test is depends more on the agent than on the test.",
    body: "With nothing changed, every test style on the one-pass lead agent failed at most about 5% of the time. On the content agent, with its revise loop, tool-based tests failed 10–33% of the time.",
  },
  {
    claim: "Comparing tool names caught a dropped tool. Path and answer checks caught nothing.",
    body: "When a prompt change made the agent skip a research tool, tool-name tests flagged it with about 87 points more than their own noise. Tests on the graph path or the final answer stayed green.",
  },
  {
    claim: "Two of the four planted bugs didn't do what their names said.",
    body: "One did the opposite of its name, and another changed only the email text, which no tool or path test can see. A detection rate means little until you check that the bug really happened.",
  },
] as const;

/** WRITEUP 4.4 and 6: facts that are counts over raw drafts, not report fields. */
export const EXTRA_FACTS = {
  placeholderShare: "85%", // lead drafts with a template placeholder such as “[Your Name]” (336/396)
};

export const LIMITS = [
  "One model: qwen2.5:7b, quantized, running locally. A larger or hosted model may be much less noisy, or noisy in other places.",
  "Two workflows, each in one domain, with invented test cases and fake, predictable tools.",
  "The four bugs were written by hand, and two didn't behave as named. Their numbers describe what each prompt change actually did.",
  "The check that each bug really happened, and the split of rule failures into stable bugs and noise, were added after seeing the results.",
  "Groups of cases are small (3–12 cases), so per-group numbers have wide error ranges.",
];
