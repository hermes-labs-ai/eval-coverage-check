import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { compareNativeTexts, pairExample } from "../../browser/pair.mjs";
import { markdown, pairReplay } from "../../browser/review.mjs";

function compare({ beforeText, afterText, rosterText, scorer }) {
  return compareNativeTexts(beforeText, afterText, rosterText, scorer).summary;
}

function link(note) {
  return note.match(/\((https:\/\/hermes-labs-ai\.github\.io\/eval-coverage-check\/#pair=[^)]+)\)/)[1];
}

function counts(url) {
  return JSON.parse(decodeURIComponent(new URL(url).hash.slice("#pair=".length)));
}

test("a partner can reconstruct both accuracies from the edited classroom note", () => {
  const lesson = readFileSync(new URL("README.md", import.meta.url), "utf8");
  const original = link(markdown(compare(pairExample())));
  assert.equal(link(lesson), original);
  const edited = { ...counts(original), ii: 0, ic: 2 };
  const note = markdown(compare(pairReplay(JSON.stringify(edited))));
  const received = counts(link(note));
  assert.deepEqual(received, { cc: 1, ci: 1, ic: 2, missing: 1, withheld: 1 });
  const { planned_cases, cc, ci, ic, ii } = compare(pairReplay(JSON.stringify(received)));
  assert.equal(planned_cases, 6);
  assert.equal(cc + ci + ic + ii, 4);
  assert.equal(cc + ci, 2);
  assert.equal(cc + ic, 3);
});
