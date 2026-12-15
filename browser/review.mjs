/** Project only the public count vocabulary from a checked summary. */
import { InputError, MAX_CASES, parseInput, STATES } from "./coverage.mjs";

export const transitions = ["cc", "ci", "ic", "ii", "missing", "withheld"];
const anomalies = ["unknown_records", "duplicate_identities", "duplicate_extra_records"];
const single = "https://hermes-labs-ai.github.io/eval-coverage-check-action/#counts=";
const pair = "https://hermes-labs.ai/research/examples/eval-coverage-check/index.html#pair=";

export function markdown(summary) {
  const counts = {};
  let headline, breakdown, note;
  if (summary.before) {
    for (const key of transitions) if (summary[key]) counts[key] = summary[key];
    if (summary.status === "held") counts.held = true;
    const { cc, ci, ic, ii, missing, withheld } = summary;
    headline = `${cc + ci + ic + ii} of ${summary.planned_cases} planned cases comparable`;
    breakdown = `Correct → incorrect **${ci}** · Incorrect → correct **${ic}**\n\n` +
      `Both correct **${cc}** · Both incorrect **${ii}** · Missing **${missing}** · Withheld **${withheld}**`;
    note = "These are supplied C/I labels. The example reproduces transition totals and the hold decision. It cannot recover individual records or reasons for missing scores.";
  } else {
    for (const key of STATES) if (summary.states[key]) counts[key] = summary.states[key];
    for (const key of anomalies) if (summary.anomalies[key]) counts[key] = summary.anomalies[key];
    headline = `${summary.score_without_error_cases} of ${summary.planned_cases} planned cases scored without error`;
    breakdown = Object.entries(counts).map(([key, n]) => `${key.replaceAll("_", " ")} **${n}**`).join(" · ");
    const status = summary.run_status;
    if (["error", "started", "cancelled"].includes(status)) counts.run_status = status;
    note = "A failed answer still counts as scored. Check missing records against the plan.";
    note += status === "not_supplied" ? " Run status was omitted. The example assumes success." : ` Run status was ${status}.`;
  }
  const url = (summary.before ? pair : single) + encodeURIComponent(JSON.stringify(counts));
  return `### Evaluation coverage · ${summary.status}\n\n**${headline}**\n\n${breakdown}\n\n${note}\n\n` +
    `[Replay with synthetic data](${url})\n\nAnyone with this link can read the counts and status. Review them before sharing.\n`;
}

/** Validate before allocating any cases. No names or text are accepted. */
export function readCounts(text) {
  const counts = parseInput(text, { maxBytes: 256 });
  const invalid = () => { throw new InputError("Use 1 to 10,000 planned cases. A held comparison can only contain missing or withheld cases."); };
  if (!counts || typeof counts !== "object" || Array.isArray(counts)) invalid();
  let total = 0;
  for (const [key, n] of Object.entries(counts)) {
    if (key === "held" && typeof n === "boolean") continue;
    if (!transitions.includes(key) || !Number.isInteger(n) || n < 0 || Object.is(n, -0)) invalid();
    if (counts.held && n && key !== "missing" && key !== "withheld") invalid();
    total += n;
  }
  if (total < 1 || total > MAX_CASES) invalid();
  return counts;
}

/** Rebuild the transitions only. Missing rows are absent on both sides.
 * Numeric labels stand in for withheld pairs. Cancellation exemplifies a hold. */
export function pairReplay(text) {
  const counts = readCounts(text);
  const roster = [], before = [], after = [];
  for (const key of transitions) {
    for (let n = 0; n < (counts[key] ?? 0); n++) {
      const row = { id: roster.length + 1, epoch: 1 };
      roster.push(row);
      if (key === "missing") continue;
      const sample = i => ({ ...row, scores: { grade: { value: key === "withheld" ? 0.5 : key[i].toUpperCase() } } });
      before.push(sample(0));
      after.push(sample(1));
    }
  }
  const log = (side, samples, status) => JSON.stringify({
    version: 2, status,
    eval: { run_id: side, eval_id: "synthetic-" + side, packages: { inspect_ai: "0.3.297" }, scorers: [{ name: "grade" }] },
    results: { total_samples: samples.length, completed_samples: samples.length },
    samples,
  });
  return {
    beforeText: log("before", before, counts.held ? "cancelled" : "success"),
    afterText: log("after", after, "success"),
    rosterText: JSON.stringify(roster),
    scorer: "grade",
  };
}
