import test from "node:test";
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { mkdtempSync, rmSync, writeFileSync, truncateSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { InputError, MAX_BYTES } from "./coverage.mjs";
import { MAX_LOG_BYTES } from "./inspect-json.mjs";
import { compareNativeTexts, pairExample } from "./pair.mjs";

const scorer = "private-marker-scorer";
const a = { id: "private-marker-case", epoch: 1 };
const b = { id: 2, epoch: 1 };
const sample = (row, value, extra = {}) => ({ ...row, scores: { [scorer]: { value } }, ...extra });
function log(samples, status = "success") {
  return JSON.stringify({
    version: 2, status,
    eval: { run_id: "private-marker-run", eval_id: "private-marker-id", packages: { inspect_ai: "0.3.295" }, scorers: [{ name: scorer }] },
    samples,
  });
}
const compare = (before, after, roster = [a]) => compareNativeTexts(before, after, JSON.stringify(roster), scorer);
const c = log([sample(a, "C")]);
const i = log([sample(a, "I")]);

test("equal totals mask opposing changes while missing and numeric cases remain separate", () => {
  const { beforeText, afterText, rosterText, scorer } = pairExample();
  const { summary, details } = compareNativeTexts(beforeText, afterText, rosterText, scorer);
  assert.deepEqual(summary.before.states, summary.after.states);
  assert.equal(summary.before.states.pass, 2);
  assert.equal(summary.before.states.fail, 2);
  assert.equal(summary.planned_cases, 6);
  assert.equal(summary.status, "incomplete");
  const kinds = ["cc", "ci", "ic", "ii", "withheld", "missing"];
  assert.deepEqual(details.map(row => row.transition), kinds);
  for (const kind of kinds) assert.equal(summary[kind], 1);
});

test("pair preserves each verified release and rejects an unverified side", () => {
  const newer = i.replace("0.3.295", "0.3.297");
  const { summary } = compare(c, newer);
  assert.equal(summary.ci, 1);
  assert.ok(summary.before.adapter.startsWith("inspect-ai/0.3.295 "));
  assert.ok(summary.after.adapter.startsWith("inspect-ai/0.3.297 "));
  const unverified = c.replace("0.3.295", "0.3.296");
  assert.throws(() => compare(unverified, newer), /Before log or roster rejected/);
  assert.throws(() => compare(newer, unverified), /After log or roster rejected/);
});

test("roster order, typed identity and epoch govern pairing even with shuffled logs", () => {
  const rows = [{ id: 1, epoch: 1 }, { id: "1", epoch: 1 }, { id: 1, epoch: 2 }];
  const before = log(rows.map((row, n) => sample(row, ["C", "I", "I"][n])).reverse());
  const after = log(rows.map((row, n) => sample(row, ["I", "C", "I"][n])));
  const { summary, details } = compare(before, after, rows);
  assert.equal(summary.status, "complete");
  assert.deepEqual(details, [
    { ...rows[0], before: "pass", after: "fail", transition: "ci" },
    { ...rows[1], before: "fail", after: "pass", transition: "ic" },
    { ...rows[2], before: "fail", after: "fail", transition: "ii" },
  ]);
});

test("a missing record on either or both sides counts once per identity", () => {
  const empty = log([]);
  for (const [left, right] of [[empty, c], [i, empty], [empty, empty]]) {
    const { summary } = compare(left, right);
    assert.equal(summary.status, "incomplete");
    assert.equal(summary.missing, 1);
    assert.equal(summary.withheld, 0);
  }
});

test("nonbinary labels, absent scorer, explicit NaN, and errors never become flips", () => {
  const error = { message: "private-marker-error" };
  const cases = [
    ...[0, 1, true, "c", "P", "skipped", { accuracy: 1 }, ["C"]].map(value => [log([sample(a, value)]), "scored"]),
    [log([a]), "no_scorer_result"],
    [log([{ ...a, scores: { other: { value: "C" } } }]), "no_scorer_result"],
    [c.replace('"C"', "NaN"), "explicit_unscored"],
    [log([sample(a, "C", { error })]), "error_with_score"],
    [log([{ ...a, error }]), "error_without_score"],
    [log([sample(a, "C", { error })]).replace('"C"', "NaN"), "error_with_unscored"],
  ];
  for (const [text, state] of cases) {
    for (const [left, right, side] of [[text, i, "before"], [c, text, "after"]]) {
      const { summary, details } = compare(left, right);
      assert.equal(summary.status, "incomplete");
      assert.equal(summary.withheld, 1);
      assert.equal(summary.missing, 0);
      assert.equal(details[0][side], state);
      assert.equal(details[0].transition, "withheld");
      assert.doesNotMatch(JSON.stringify(summary), /private-marker/);
    }
  }
});

test("a hold on either side suppresses all transitions, including otherwise clean pairs", () => {
  const good = log([sample(a, "C"), sample(b, "I")]);
  const changed = [sample(a, "I"), sample(b, "C")];
  const bad = [
    ...["error", "started", "cancelled"].map(status => log(changed, status)),
    log([...changed, sample(b, "C")]),
    log([...changed, sample({ id: 3, epoch: 1 }, "I")]),
  ];
  for (const text of bad) {
    for (const [left, right] of [[text, good], [good, text]]) {
      const { summary, details } = compare(left, right, [a, b, { id: 4, epoch: 1 }]);
      assert.equal(summary.status, "held");
      assert.equal(summary.withheld, 2);
      assert.equal(summary.missing, 1);
      assert.equal(summary.cc + summary.ci + summary.ic + summary.ii, 0);
      assert.deepEqual(details.map(row => row.transition), ["withheld", "withheld", "missing"]);
    }
  }
  assert.equal(compare(good, bad[3], [a, b]).details[1].after, "ambiguous_record");
  assert.equal(compare(good, bad[4], [a, b]).summary.after.anomalies.unknown_records, 1);
});

test("rejected evidence never yields a partial comparison", () => {
  for (const text of [
    "{", c.replace('"value":"C"', '"value":"C","value":"I"'), c.replace("0.3.295", "0.3.294"),
    c.replace('"samples"', '"header"'), c.replaceAll(scorer, "other"), c.replace('"C"', "Infinity"),
    log([sample(a, null)]), log([sample(a, "C", { invalidation: { reason: "private-marker" } })]),
  ]) {
    assert.throws(() => compare(text, i), /^InputError: Before log or roster rejected/);
    assert.throws(() => compare(c, text), /^InputError: After log or roster rejected/);
  }
  for (const roster of [[], [a, a], [{ id: 0, epoch: 0 }]]) assert.throws(() => compare(c, i, roster), InputError);
});

test("CLI emits aggregate JSON with byte hashes and bounded, private failures", t => {
  const dir = mkdtempSync(join(tmpdir(), "private-marker-pair-"));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  const paths = ["before", "after", "roster"].map(name => join(dir, name));
  const cli = fileURLToPath(new URL("./check-pair.mjs", import.meta.url));
  function run(expected, args = [...paths, scorer]) {
    const { stdout, stderr, status } = spawnSync(process.execPath, [cli, ...args], { encoding: "utf8", timeout: 10000 });
    assert.equal(status, expected);
    assert.doesNotMatch(stdout + stderr, /private-marker|stack trace|ENOENT/);
    if (expected === 2) {
      assert.equal(stdout, "");
      assert.ok(stderr);
    } else assert.equal(stderr, "");
    return stdout;
  }
  const strict = ["--fail-on-regression", ...paths, scorer];
  const left = log([sample(a, "C"), sample(b, "I")]);
  const right = log([sample(b, "C"), sample(a, "I")]);
  paths.forEach((path, n) => writeFileSync(path, [left, right, JSON.stringify([a, b])][n]));
  const receipt = run(3, strict);
  assert.equal(receipt, run(0));
  assert.equal(JSON.parse(receipt).ci, 1);
  writeFileSync(paths[1], left);
  run(0, strict); // A stable incorrect label is not a regression.
  writeFileSync(paths[1], log([sample(a, "C"), sample(b, "C")]));
  run(0, strict);
  writeFileSync(paths[1], i);
  assert.equal(JSON.parse(run(1, strict)).ci, 1);
  writeFileSync(paths[1], log([sample(a, "I")], "error"));
  assert.equal(JSON.parse(run(1, strict)).status, "held");
  writeFileSync(paths[1], "{");
  run(2, strict);
  run(2, ["--unknown", ...paths, scorer]);
  const roster = JSON.stringify([a]);
  const inputs = [c, i + "\n", roster];
  paths.forEach((path, n) => writeFileSync(path, inputs[n]));
  const hashes = inputs.map(text => createHash("sha256").update(text).digest("hex"));
  assert.deepEqual(JSON.parse(run(0)), {
    ...compare(c, i).summary,
    before_log_sha256: hashes[0], after_log_sha256: hashes[1], roster_sha256: hashes[2],
  });
  writeFileSync(paths[1], log([sample(a, "I", { error: "private-marker-error" })]));
  assert.equal(JSON.parse(run(1)).withheld, 1);
  writeFileSync(paths[1], log([sample(a, "I")], "error"));
  assert.equal(JSON.parse(run(1)).status, "held");
  writeFileSync(paths[1], "private-marker-bad-json");
  run(2);
  writeFileSync(paths[1], Buffer.from([0xff]));
  run(2);
  truncateSync(paths[1], MAX_LOG_BYTES + 1);
  run(2);
  writeFileSync(paths[1], i);
  truncateSync(paths[2], MAX_BYTES + 1);
  run(2);
  rmSync(paths[2]);
  run(2);
  run(2, []);
  assert.match(run(0, ["--help"]), /Exit 1/);
});

import { pairReplay, markdown, transitions } from "./review.mjs";

test("share a comparison, rerun just the transitions and share it again", () => {
  for (const counts of [
    { cc: 10_000 }, { ci: 1, ic: 1 }, { missing: 1 }, { withheld: 1 },
    { missing: 1, withheld: 2, held: true }, { missing: 3, held: true },
    { cc: 1, ci: 2, ic: 3, ii: 4, missing: 5, withheld: 6 },
  ]) {
    const {beforeText, afterText, rosterText, scorer} = pairReplay(JSON.stringify(counts));
    const {summary} = compareNativeTexts(beforeText, afterText, rosterText, scorer);
    for (const key of transitions) assert.equal(summary[key], counts[key] ?? 0);
    assert.equal(summary.status === "held", Boolean(counts.held));
    assert.ok(markdown(summary).includes("(https://hermes-labs-ai.github.io/eval-coverage-check/#pair="));
    const fragment = markdown(summary).match(/#pair=([^)]+)/)[1];
    assert.deepEqual(JSON.parse(decodeURIComponent(fragment)), counts);
  }
});

test("do not construct a comparison from arbitrary or inconsistent values", () => {
  for (const input of ['{}', 'null', '[]', '{"cc":1,"cc":2}', '{"unknown":1}', '{"ii":1,"id":"case"}',
    '{"cc":-1,"ci":2}', '{"ci":"1"}', '{"ic":true}', '{"ic":1.5}', '{"cc":1,"held":true}',
    '{"missing":1,"held":1}', '{"missing":1,"withheld":10000}', ' '.repeat(257) + '{"ii":1}']) {
    assert.throws(() => pairReplay(input), InputError);
  }
});
