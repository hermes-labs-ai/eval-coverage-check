import { markdown, pairReplay, readCounts, transitions } from "./review.mjs";
import { compareNativeTexts, pairExample } from "./pair.mjs";
import { audit, EXAMPLE, MAX_BYTES } from "./coverage.mjs";
import { inspectNativeText, MAX_LOG_BYTES } from "./inspect-json.mjs";

const $ = id => document.getElementById(id);
const labels = {
  pass: ["Reported pass", "The producer supplied C / pass; no recorded error."],
  fail: ["Reported fail", "The producer supplied I / fail; no recorded error."],
  scored: ["Other recorded score", "A score exists; this check does not apply a pass threshold."],
  explicit_unscored: ["Explicitly unscored", "The selected scorer supplied an explicit unscored result."],
  no_scorer_result: ["No scorer result", "A record exists, but the selected scorer supplied no score."],
  error_with_score: ["Error with score", "A score and an execution error coexist; it is not counted as error-free evidence."],
  error_with_unscored: ["Error with unscored", "An error and an explicit unscored result coexist."],
  error_without_score: ["Error without score", "A record has an error and no selected scorer result."],
  missing_record: ["Missing record", "The planned ID and epoch have no record in this log."],
  ambiguous_record: ["Ambiguous record", "Multiple records share this planned identity; none is selected."],
};
const outcomes = Object.fromEntries([...$("transition").options].map(option => [option.value, option.text]));
let receipt = null;
let pairs = [];
let sequence = 0;
const sha256 = async bytes => [...new Uint8Array(await crypto.subtle.digest("SHA-256", bytes))].map(n => n.toString(16).padStart(2, "0")).join("");
function cell(row, content, kind = "td") {
  const node = document.createElement(kind); node.textContent = String(content); row.append(node);
}
function metrics(items) {
  for (const [number, label] of items) {
    const metric = document.createElement("div"); metric.className = "metric";
    const strong = document.createElement("strong"); strong.textContent = String(number);
    const span = document.createElement("span"); span.textContent = label;
    metric.append(strong, span); $("metrics").append(metric);
  }
}
function anomaliesFor(summary) {
  const { unknown_records, duplicate_identities, duplicate_extra_records } = summary.anomalies;
  const anomalies = [];
  if (unknown_records) anomalies.push(`${unknown_records} unplanned record(s), excluded from the planned denominator`);
  if (duplicate_identities) anomalies.push(`${duplicate_identities} duplicate identity group(s), ${duplicate_extra_records} extra record(s)`);
  if (summary.run_status !== "success" && summary.run_status !== "not_supplied") anomalies.push(`native run status ${summary.run_status}; a non-successful run is held`);
  return anomalies;
}
function renderSingle({summary, details}) {
  $("result-title").textContent = summary.status === "complete" ? "Score evidence is complete." : summary.status === "held" ? "Resolve the held records first." : "Some score evidence is missing.";
  metrics([[summary.planned_cases, "planned cases"], [summary.record_present_cases, "with at least one record"], [summary.score_without_error_cases, "with a score and no error"]]);
  $("native").textContent = summary.native ? `Native run status: ${summary.native.status} · native total: ${summary.native.total_samples ?? "unknown"} · native completed: ${summary.native.completed_samples ?? "unknown"}` : "This example supplies five planned cases and four records. It is not a model benchmark.";
  $("interpretation").textContent = summary.status === "complete" ? "Every planned identity has one score-bearing record without an execution error. Reported failures remain failures; this does not establish answer correctness or scorer quality." : "Missing, unscored and errored cases stay in the planned denominator. The log alone does not establish why a record or score is absent.";
  $("states").replaceChildren();
  for (const [state, value] of Object.entries(summary.states)) {
    const row = document.createElement("tr"); cell(row, labels[state][0]); cell(row, value); cell(row, labels[state][1]); $("states").append(row);
  }
  $("cases").replaceChildren();
  for (const item of details) {
    const row = document.createElement("tr"); cell(row, item.id); cell(row, typeof item.id); cell(row, item.epoch); cell(row, labels[item.state][0]); $("cases").append(row);
  }
  const anomalies = anomaliesFor(summary);
  $("anomalies").textContent = anomalies.length ? `Held: ${anomalies.join("; ")}. Fix identity/run problems before interpreting coverage.` : "No unplanned or duplicate identities were found in the supplied records.";
}
function filterCases() {
  const choice = $("transition").value;
  const rows = document.createDocumentFragment();
  for (const item of pairs) {
    if (choice && item.transition !== choice) continue;
    const row = document.createElement("tr");
    cell(row, item.id); cell(row, typeof item.id); cell(row, item.epoch);
    cell(row, labels[item.before][0]); cell(row, labels[item.after][0]);
    cell(row, outcomes[item.transition]); rows.append(row);
  }
  $("match-count").textContent = `${rows.childElementCount} of ${pairs.length} planned cases`;
  $("cases").replaceChildren(rows);
}
$("transition").addEventListener("change", filterCases);

function renderPair({summary, details}) {
  const { before, after, planned_cases, ic, ci, cc, ii, missing, withheld, status } = summary;
  const held = status === "held";
  const matched = ic + ci + cc + ii;
  $("result-title").textContent = held ? `Comparison on hold for ${planned_cases} planned cases.` : `${matched} of ${planned_cases} cases comparable.`;
  const counts = held ? [] : [[ic, "Improved · I → C"], [ci, "Regressed · C → I"], [cc, "Both correct · C → C"], [ii, "Both incorrect · I → I"]];
  metrics([...counts, [missing, "Missing record"], [withheld, "Withheld"]]);
  $("native").textContent = held ? "" : `Among comparable cases · Before ${cc + ci} C / ${ii + ic} I · After ${cc + ic} C / ${ii + ci} I`;
  $("interpretation").textContent = "Missing means a planned case has no record in one or both runs. " +
    (held ? "All remaining pairs are withheld until both runs succeed without duplicate or unplanned identities." :
    "Withheld pairs have both records and lack two error-free C or I scores. Changes reflect the scorer’s labels only.");
  $("anomalies").textContent = [["Before", before], ["After", after]]
    .flatMap(([side, run]) => anomaliesFor(run).map(reason => `${side} · ${reason}.`)).join(" ");
  pairs = details;
  filterCases();
}
function render(result, isExample) {
  const { summary } = result;
  receipt = summary;
  $("example-label").textContent = isExample ? "Designed example · no model executed" : "Your selected local files";
  $("status").textContent = summary.status === "complete" ? "Coverage complete" : summary.status === "held" ? "Held" : "Incomplete";
  $("status").dataset.status = summary.status;
  const paired = Boolean(summary.before);
  for (const id of ["pair-filter", "match-count", "second-state", "outcome"]) $(id).hidden = !paired;
  $("state-table").hidden = paired;
  $("metrics").classList.toggle("paired", paired);
  $("metrics").classList.toggle("held", paired && summary.status === "held");
  $("first-state").textContent = paired ? "Before" : "State";
  if (paired) renderPair(result);
  else renderSingle(result);
  $("result").hidden = false;
  $("input-error").hidden = true;
  $("review").disabled = false;
  $("download").disabled = false;
  $("result-title").focus({ preventScroll: true });
  $("result").scrollIntoView({ block: "start" });
}
async function read(file, limit) {
  if (!file) throw new Error("Choose each required file.");
  if (file.size > limit) throw new Error("A selected file exceeds the documented size limit.");
  const bytes = await file.arrayBuffer();
  if (bytes.byteLength > limit) throw new Error("A selected file exceeds the documented size limit.");
  return { bytes, text: new TextDecoder("utf-8", { fatal: true }).decode(bytes) };
}
function resetResults() {
  sequence++;
  receipt = null;
  pairs = [];
  $("check").disabled = false;
  $("review").disabled = true;
  $("download").disabled = true;
  $("result").hidden = true;
  $("local").open = false;
  $("transition").value = "";
  $("input-error").hidden = true;
  for (const id of ["cases", "states", "metrics", "native", "interpretation", "anomalies", "input-error", "match-count", "result-title"]) $(id).replaceChildren();
}
function updateMode() {
  const paired = $("paired").checked;
  $("after-field").hidden = !paired;
  $("after-file").disabled = !paired;
  if (!paired) $("after-file").value = "";
  $("log-label").textContent = paired ? "Before · Full native JSON dump" : "Full native JSON dump";
  $("action").textContent = paired ? "Compare runs" : "Check coverage";
}
$("check-form").addEventListener("input", resetResults);
$("paired").addEventListener("change", updateMode);

async function compare(before, after, roster, scorer) {
  const result = compareNativeTexts(before.text, after.text, roster.text, scorer);
  result.summary.before_log_sha256 = await sha256(before.bytes);
  result.summary.after_log_sha256 = await sha256(after.bytes);
  result.summary.roster_sha256 = await sha256(roster.bytes);
  return result;
}
async function run(isExample, build) {
  resetResults();
  const current = sequence;
  $("check").disabled = true;
  try {
    const result = await build();
    if (current === sequence) render(result, isExample);
  } catch (error) {
    if (current !== sequence) return;
    resetResults();
    $("input-error").textContent = error.message;
    $("input-error").hidden = false;
  } finally { if (current === sequence) $("check").disabled = false; }
}
$("example").addEventListener("click", () => run(true, async () => {
  const result = audit(EXAMPLE);
  result.summary.source_sha256 = await sha256(new TextEncoder().encode(JSON.stringify(EXAMPLE)));
  return result;
}));
$("compare").addEventListener("click", () => run(true, () => {
  const { beforeText, afterText, rosterText, scorer } = pairExample();
  const input = text => ({ text, bytes: new TextEncoder().encode(text) });
  return compare(input(beforeText), input(afterText), input(rosterText), scorer);
}));
$("check-form").addEventListener("submit", event => {
  event.preventDefault();
  run(false, async () => {
    const scorer = $("scorer").value;
    const [log, roster, after] = await Promise.all([
      read($("log-file").files[0], MAX_LOG_BYTES),
      read($("roster-file").files[0], MAX_BYTES),
      $("paired").checked ? read($("after-file").files[0], MAX_LOG_BYTES) : null,
    ]);
    if (after) return compare(log, after, roster, scorer);
    const result = inspectNativeText(log.text, roster.text, scorer);
    result.summary.source_log_sha256 = await sha256(log.bytes);
    result.summary.roster_sha256 = await sha256(roster.bytes);
    return result;
  });
});
$("clear").addEventListener("click", () => {
  resetResults();
  $("check-form").reset();
  if (location.hash.startsWith("#pair=")) {
    history.replaceState(null, "", location.pathname + location.search);
    $("pair-editor").hidden = true;
    $("replay-form").reset();
  }
  updateMode();
});
function save(contents, type, name) {
  const url = URL.createObjectURL(new Blob([contents], { type }));
  const link = document.createElement("a"); link.href = url; link.download = name; link.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
$("download").addEventListener("click", () => {
  if (receipt) save(JSON.stringify(receipt, null, 2) + "\n", "application/json", "eval-coverage-receipt.json");
});
$("review").addEventListener("click", () => {
  if (receipt) save(markdown(receipt), "text/markdown;charset=utf-8", "eval-coverage-review.md");
});

const replay = $("replay-form");
function loadReplay() {
  const active = location.hash.startsWith("#pair=");
  const wasEditing = !$("pair-editor").hidden;
  if (active || wasEditing) resetResults();
  $("pair-editor").hidden = !active;
  if (!active) {
    // The native anchor jump targets the old layout, before the replay and results collapse.
    if (wasEditing && location.hash === "#your-run") $("your-run").scrollIntoView({ block: "start" });
    return;
  }
  const raw = location.hash.slice(6);
  let counts;
  try {
    if (raw.length > 768) throw new Error();
    counts = readCounts(decodeURIComponent(raw));
    $("replay-error").hidden = true;
  } catch {
    counts = {};
    $("replay-error").textContent = "Invalid replay link. Enter counts to try a new example.";
    $("replay-error").hidden = false;
  }
  for (const key of transitions) replay.elements[key].value = counts[key] ?? 0;
  replay.elements.held.checked = counts.held === true;
  $("pair-editor").scrollIntoView({ block: "start" });
}
replay.addEventListener("input", () => {
  resetResults();
  $("replay-error").hidden = true;
});
replay.addEventListener("submit", event => {
  event.preventDefault();
  const counts = Object.fromEntries(transitions.map(key => [key, replay.elements[key].valueAsNumber]));
  counts.held = replay.elements.held.checked;
  let example;
  try {
    example = pairReplay(JSON.stringify(counts));
  } catch (error) {
    $("replay-error").textContent = error.message;
    $("replay-error").hidden = false;
    return;
  }
  $("replay-error").hidden = true;
  run(true, () => {
    const input = text => ({ text, bytes: new TextEncoder().encode(text) });
    return compare(input(example.beforeText), input(example.afterText), input(example.rosterText), example.scorer);
  });
});
window.addEventListener("hashchange", loadReplay);
loadReplay();

// The page can paint before the module graph loads. Bind the handlers first.
// Only updateMode decides whether the second file input is available.
for (const id of ["example", "compare", "paired", "log-file", "roster-file", "scorer", "check", "clear"]) {
  $(id).disabled = false;
}
updateMode();
