import test from "node:test";
import assert from "node:assert/strict";
import { audit, EXAMPLE, inspectText, parseInput, MAX_BYTES } from "./coverage.mjs";
import { inspectNativeText } from "./inspect-json.mjs";
const copy = value => structuredClone(value);
const complete = () => ({ schema_version: 1, run: { id: "fixture", attempt: "1", scorer: "answer" }, planned: [{ id: "a", epoch: 1 }, { id: "b", epoch: 1 }], records: [{ id: "a", epoch: 1, outcome: "pass", error: false }, { id: "b", epoch: 1, outcome: "fail", error: false }] });
function native() {
  return { version: 2, status: "success", eval: { run_id: "fixture-run", eval_id: "fixture-eval", packages: { inspect_ai: "0.3.295" }, scorers: [{ name: "answer" }] }, results: { total_samples: 2, completed_samples: 2 }, samples: [{ id: "a", epoch: 1, scores: { answer: { value: "C" } } }, { id: "b", epoch: 1, scores: { answer: { value: "I" } } }] };
}
test("designed example preserves all five planned states", () => {
  const { summary } = audit(EXAMPLE);
  assert.equal(summary.status, "incomplete");
  assert.equal(summary.planned_cases, 5);
  assert.equal(summary.score_without_error_cases, 1);
  assert.equal(summary.states.missing_record, 1);
  assert.equal(summary.states.explicit_unscored, 1);
  assert.equal(summary.states.no_scorer_result, 1);
  assert.equal(summary.states.error_without_score, 1);
  assert.equal(Object.values(summary.states).reduce((a, b) => a + b), 5);
});
test("complete coverage can contain reported evaluation failures", () => {
  const { summary } = audit(complete()); assert.equal(summary.status, "complete"); assert.equal(summary.states.fail, 1);
});
test("numeric and textual identities remain distinct across epochs", () => {
  const input = complete(); input.planned = [{ id: 1, epoch: 1 }, { id: "1", epoch: 1 }, { id: 1, epoch: 2 }];
  input.records = [{ id: "1", epoch: 1, outcome: "pass", error: false }];
  const { summary } = audit(input); assert.equal(summary.states.pass, 1); assert.equal(summary.states.missing_record, 2);
});
test("duplicated observed identity is held, never arbitrarily selected", () => {
  const input = complete(); input.records.push(copy(input.records[0]));
  const { summary } = audit(input); assert.equal(summary.status, "held"); assert.equal(summary.states.ambiguous_record, 1); assert.equal(summary.score_without_error_cases, 1);
});
test("unplanned rows do not enlarge the planned denominator", () => {
  const input = complete(); input.records.push({ id: "unplanned", epoch: 1, outcome: "pass", error: false });
  const { summary } = audit(input); assert.equal(summary.status, "held"); assert.equal(summary.planned_cases, 2); assert.equal(summary.anomalies.unknown_records, 1);
});
test("score and error coexist without counting as error-free score evidence", () => {
  const input = complete(); input.records[0].error = true;
  const { summary } = audit(input); assert.equal(summary.states.error_with_score, 1); assert.equal(summary.score_without_error_cases, 1); assert.equal(summary.score_with_error_cases, 1); assert.equal(summary.status, "incomplete");
});
test("explicit unscored with an error stays distinct", () => {
  const input = complete(); input.records[0] = { ...input.records[0], outcome: "unscored", error: true };
  assert.equal(audit(input).summary.states.error_with_unscored, 1);
});
test("duplicate plan, empty plan, and invalid epochs are rejected", () => {
  for (const change of [i => i.planned.push(copy(i.planned[0])), i => i.planned = [], i => i.planned[0].epoch = 0, i => i.planned[0].id = false, i => i.planned[0].id = -0, i => i.planned[0].id = 2 ** 53]) {
    const input = complete(); change(input); assert.throws(() => audit(input));
  }
});
test("missing error classification and extra raw-content fields are rejected", () => {
  let input = complete(); delete input.records[0].error; assert.throws(() => audit(input));
  input = complete(); input.records[0].prompt = "unwanted private text"; assert.throws(() => audit(input));
});
test("export omits identifiers and raw metadata", () => {
  const input = complete(); input.run.id = "PRIVATE_RUN"; input.planned[0].id = "PRIVATE_CASE"; input.records[0].id = "PRIVATE_CASE";
  const text = JSON.stringify(audit(input).summary); assert.ok(!text.includes("PRIVATE"));
});
test("strict text parser rejects duplicate keys, trailing content, nonfinite and excessive nesting", () => {
  for (const text of ['{"a":1,"a":2}', '{"a":1,"\\u0061":2}', '[1,]', '1 x', 'NaN', 'Infinity', '\u00a0{}', '['.repeat(42) + '0' + ']'.repeat(42)]) assert.throws(() => parseInput(text));
});
test("strict text parser handles escaped strings and prototype names safely", () => {
  const parsed = parseInput('{"__proto__":{"polluted":true},"quote":"a\\\"b","slash":"\\\\"}');
  assert.equal(Object.getPrototypeOf(parsed), null); assert.equal(parsed.quote, 'a"b'); assert.equal({}.polluted, undefined);
});
test("oversize normalized input is rejected", () => assert.throws(() => inspectText(" ".repeat(MAX_BYTES + 1))));
test("native C/I output labels do not hide a reported failure", () => {
  const { summary } = inspectNativeText(JSON.stringify(native()), JSON.stringify(complete().planned), "answer");
  assert.equal(summary.status, "complete"); assert.equal(summary.states.fail, 1); assert.equal(summary.native.completed_samples, 2);
});
test("native adapter reports only the exact releases verified by replay", () => {
  const log = native();
  const inspect = () => inspectNativeText(JSON.stringify(log), JSON.stringify(complete().planned), "answer");
  for (const version of ["0.3.295", "0.3.297", "0.3.298", "0.3.299"]) {
    log.eval.packages.inspect_ai = version;
    assert.ok(inspect().summary.adapter.startsWith(`inspect-ai/${version} `));
  }
  for (const version of ["0.3.296", "0.3.300", "0.3.299rc1", "0.3.300.dev1"]) {
    log.eval.packages.inspect_ai = version;
    assert.throws(inspect, error => error.message.startsWith(`This log comes from Inspect AI ${version}. `)
      && error.message.includes("supports Inspect AI 0.3.295, 0.3.297, 0.3.298 or 0.3.299. ")
      && error.message.includes("eval-coverage-check/releases"));
  }
  for (const [version, base] of [["0.3.299+PRIVATE", "0.3.299"], ["0.3.300.dev1+PRIVATE", "0.3.300.dev1"], ["0.3.299+PRIVATE\r", "0.3.299"]]) {
    log.eval.packages.inspect_ai = version;
    assert.throws(inspect, error => error.message.startsWith(`This log comes from a local build of Inspect AI ${base}. `)
      && !error.message.includes("PRIVATE"));
  }
  for (const version of ["PRIVATE", "0.3.299PRIVATE", "0.3.299 ", "0.3.299\n", "0.3." + "9".repeat(99), ["0.3.299"], null, undefined]) {
    log.eval.packages.inspect_ai = version;
    assert.throws(inspect, error => error.message.startsWith("This log comes from an unknown Inspect AI version. ")
      && !error.message.includes("PRIVATE"));
  }
});
test("native NaN, absent scorer, missing record, and score+error remain separate", () => {
  const log = native(); log.samples[0].scores.answer.value = "TOKEN_NAN"; log.samples[1].error = { message: "PRIVATE_ERROR" };
  const text = JSON.stringify(log).replace('"TOKEN_NAN"', "NaN");
  const { summary } = inspectNativeText(text, JSON.stringify([...complete().planned, { id: "missing", epoch: 1 }]), "answer");
  assert.equal(summary.states.explicit_unscored, 1); assert.equal(summary.states.error_with_score, 1); assert.equal(summary.states.missing_record, 1); assert.ok(!JSON.stringify(summary).includes("PRIVATE"));
  log.samples[0].scores = {}; assert.equal(inspectNativeText(JSON.stringify(log), JSON.stringify(complete().planned), "answer").summary.states.no_scorer_result, 1);
});
test("null and infinite native selected scores are rejected instead of guessed", () => {
  const log = native(); log.samples[0].scores.answer.value = null; assert.throws(() => inspectNativeText(JSON.stringify(log), JSON.stringify(complete().planned), "answer"));
  log.samples[0].scores.answer.value = "INF_TOKEN"; assert.throws(() => inspectNativeText(JSON.stringify(log).replace('"INF_TOKEN"', "Infinity"), JSON.stringify(complete().planned), "answer"));
});
test("unknown native scorer, header-only dump and unverified version are rejected", () => {
  const log = native(); assert.throws(() => inspectNativeText(JSON.stringify(log), JSON.stringify(complete().planned), "typo"));
  delete log.samples; assert.throws(() => inspectNativeText(JSON.stringify(log), JSON.stringify(complete().planned), "answer"));
  const other = native(); other.eval.packages.inspect_ai = "0.0.0"; assert.throws(() => inspectNativeText(JSON.stringify(other), JSON.stringify(complete().planned), "answer"));
});
test("non-success native run is held even when every planned case has a score", () => {
  const log = native(); log.status = "error";
  const { summary } = inspectNativeText(JSON.stringify(log), JSON.stringify(complete().planned), "answer"); assert.equal(summary.status, "held"); assert.equal(summary.score_without_error_cases, 2);
});
test("unrecognized native run status and arbitrary native counts are rejected", () => {
  const log = native(); log.status = "PRIVATE"; assert.throws(() => inspectNativeText(JSON.stringify(log), JSON.stringify(complete().planned), "answer"));
  log.status = "success"; log.results.completed_samples = "PRIVATE"; assert.throws(() => inspectNativeText(JSON.stringify(log), JSON.stringify(complete().planned), "answer"));
});
test("every accepted planned identity is partitioned once for mixed anomalies", () => {
  const input = complete(); input.records = [...input.records, copy(input.records[0]), { id: "x", epoch: 2, outcome: "unscored", error: false }];
  const { summary } = audit(input); assert.equal(Object.values(summary.states).reduce((a, b) => a + b), summary.planned_cases); assert.equal(summary.anomalies.duplicate_extra_records, 1);
});
test("invalidated evidence cannot establish single-run coverage", () => {
  const log = native();
  const run = () => inspectNativeText(JSON.stringify(log), JSON.stringify(complete().planned), "answer");
  log.invalidated = true;
  assert.throws(run, /Invalidated/);
  log.invalidated = false;
  assert.equal(run().summary.status, "complete");
  log.samples[0].invalidation = { reason: "withdrawn" };
  assert.throws(run, /invalidated/);
});
