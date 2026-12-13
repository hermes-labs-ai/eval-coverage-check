/** Compare supplied Inspect C/I labels against the same independent roster. */
import { InputError } from "./coverage.mjs";
import { inspectNativeText } from "./inspect-json.mjs";

function inspectSide(side, text, roster, scorer) {
  try {
    return inspectNativeText(text, roster, scorer);
  } catch (error) {
    if (error instanceof InputError) throw new InputError(`${side} log or roster rejected. ${error.message}`);
    throw error;
  }
}

function transition(before, after, held) {
  if (before === "missing_record" || after === "missing_record") return "missing";
  if (held) return "withheld";
  if (before === "pass" && after === "pass") return "cc";
  if (before === "pass" && after === "fail") return "ci";
  if (before === "fail" && after === "pass") return "ic";
  if (before === "fail" && after === "fail") return "ii";
  return "withheld";
}

export function compareNativeTexts(beforeText, afterText, rosterText, scorer) {
  const before = inspectSide("Before", beforeText, rosterText, scorer);
  const after = inspectSide("After", afterText, rosterText, scorer);
  const held = before.summary.status === "held" || after.summary.status === "held";
  const counts = { cc: 0, ci: 0, ic: 0, ii: 0, missing: 0, withheld: 0 };

  // audit() matches typed IDs and epochs, then emits one row per roster entry
  // in roster order. Neither log's sample order determines the pairing.
  const details = before.details.map(({ id, epoch, state }, index) => {
    const next = after.details[index].state;
    const kind = transition(state, next, held);
    counts[kind]++;
    return { id, epoch, before: state, after: next, transition: kind };
  });
  const summary = {
    report_schema_version: 1,
    status: held ? "held" : counts.missing || counts.withheld ? "incomplete" : "complete",
    planned_cases: details.length,
    ...counts,
    before: before.summary,
    after: after.summary,
    boundary: "Supplied C/I labels only, in before-to-after order. Missing means either record is absent. A hold withholds all present pairs. No check of task or scorer equivalence, correctness, or statistical significance.",
  };
  return { summary, details };
}

/** Synthetic native-shaped inputs. Both logs have two C and two I labels. */
export function pairExample() {
  const scorer = "answer";
  const roster = ["kept-c", "c-to-i", "i-to-c", "kept-i", "numeric", "missing"].map(id => ({ id, epoch: 1 }));
  function log(side, values) {
    const samples = values.map((value, i) => ({ ...roster[i], scores: { [scorer]: { value } } }));
    if (side === "after") samples.reverse();
    return JSON.stringify({
      version: 2, status: "success",
      eval: { run_id: side, eval_id: `synthetic-${side}`, packages: { inspect_ai: "0.3.295" }, scorers: [{ name: scorer }] },
      results: { total_samples: samples.length, completed_samples: samples.length },
      samples,
    }, null, 2);
  }
  return {
    beforeText: log("before", ["C", "C", "I", "I", 0.5]),
    afterText: log("after", ["C", "I", "C", "I", 0.5]),
    rosterText: JSON.stringify(roster, null, 2),
    scorer,
  };
}
