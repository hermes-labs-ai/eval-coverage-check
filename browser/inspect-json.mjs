/** A narrow reader for `inspect log dump` output from verified Inspect AI releases. */
import { parseInput, audit, InputError, MAX_CASES, VERSION } from "./coverage.mjs";
// Each entry was checked against real logs from that release. Keep the list in
// step with src/eval_coverage_check/inspect.py.
const VERIFIED_VERSIONS = ["0.3.295", "0.3.297", "0.3.298", "0.3.299"];
export const INSPECT_VERSIONS = `${VERIFIED_VERSIONS.slice(0, -1).join(", ")} or ${VERIFIED_VERSIONS.at(-1)}`;
export const MAX_LOG_BYTES = 20 * 1024 * 1024;
function fail(message) { throw new InputError(message); }
function obj(value, name) {
  if (value === null || typeof value !== "object" || Array.isArray(value)) fail(`${name}: expected an object.`);
}
function count(value, name) {
  if (value !== null && value !== undefined && (!Number.isSafeInteger(value) || value < 0)) fail(`${name}: expected a nonnegative safe integer or null.`);
  return value ?? null;
}
function requireSupported(log) {
  if (log.version !== 2) fail(`Expected Inspect log format 2. This log has format ${Number.isSafeInteger(log.version) ? log.version : "unknown"}.`);
  obj(log.eval, "Inspect eval");
  obj(log.eval.packages, "Inspect packages");
  const version = log.eval.packages.inspect_ai;
  if (VERIFIED_VERSIONS.includes(version)) return;
  // Show only the public version number. A local label such as
  // 0.3.299+client can name a customer or project in CI logs.
  const named = typeof version === "string" && /^([0-9]{1,9}(?:\.[0-9]{1,9}){1,3}(?:(?:a|b|rc)[0-9]{1,9})?(?:\.post[0-9]{1,9})?(?:\.dev[0-9]{1,9})?)(\+[\s\S]*)?$/.exec(version);
  const source = named ? `${named[2] ? "a local build of " : ""}Inspect AI ${named[1]}` : "an unknown Inspect AI version";
  fail(`This log comes from ${source}. `
    + `Eval Coverage Check ${VERSION} supports Inspect AI ${INSPECT_VERSIONS}. `
    + "Other versions are refused because a wrong count is worse than no count. "
    + "Keep this log and look for a newer release at "
    + "https://github.com/hermes-labs-ai/eval-coverage-check/releases, "
    + "or run the evaluation again with a supported version. "
    + "Exporting the log again does not change its version.");
}
export function normalizeInspect(log, planned, scorer) {
  obj(log, "Inspect log");
  requireSupported(log);
  if (Object.hasOwn(log, "invalidated") && log.invalidated !== false) fail("Invalidated logs are unsupported.");
  if (!["success", "error", "cancelled", "started"].includes(log.status)) fail("Unrecognized native run status.");
  if (!Array.isArray(log.samples)) fail("A full native dump with a samples array is required; header-only logs cannot establish sample coverage.");
  if (log.samples.length > MAX_CASES) fail("Native log has more than 10,000 samples.");
  if (!Array.isArray(log.eval.scorers)) fail("Native log is missing scorer declarations.");
  const known = new Set();
  for (const declaration of log.eval.scorers) {
    obj(declaration, "Scorer declaration");
    if (declaration.score_name != null && typeof declaration.score_name !== "string") fail("Invalid scorer key.");
    const name = declaration.score_name || declaration.name;
    if (typeof name !== "string") fail("Invalid native scorer declaration.");
    // Inspect can assign numeric suffixes per sample across scoring passes.
    if (known.has(name) && typeof scorer === "string" && scorer.startsWith(name)) {
      const suffix = scorer.slice(name.length);
      if (!suffix || /^[1-9][0-9]*$/.test(suffix)) {
        fail("Repeated Inspect scorer name. Use a log with distinct score names.");
      }
    }
    known.add(name);
  }
  const records = log.samples.map((sample, index) => {
    obj(sample, `sample[${index}]`);
    if (sample.invalidation != null) fail("Cannot audit runs containing invalidated samples.");
    const scores = sample.scores ?? Object.create(null);
    obj(scores, `sample[${index}].scores`);
    for (const name of Object.keys(scores)) known.add(name);
    if (sample.error !== undefined && sample.error !== null && typeof sample.error !== "string") obj(sample.error, `sample[${index}].error`);
    let outcome;
    if (!Object.hasOwn(scores, scorer)) outcome = "no_scorer_result";
    else {
      const score = scores[scorer]; obj(score, `sample[${index}].score`);
      if (!Object.hasOwn(score, "value") || score.value === null) fail("Selected native score has no supported value; null is not treated as unscored.");
      const value = score.value;
      if (typeof value === "number" && Number.isNaN(value)) outcome = "unscored";
      else if (typeof value === "number" && !Number.isFinite(value)) fail("An infinite selected score is unsupported.");
      else if (value === "C") outcome = "pass";
      else if (value === "I") outcome = "fail";
      else outcome = "scored";
    }
    return { id: sample.id, epoch: sample.epoch, outcome, error: sample.error !== undefined && sample.error !== null };
  });
  if (!known.has(scorer)) fail("Selected scorer does not exist in this log.");
  if (log.results !== null && log.results !== undefined) obj(log.results, "Native results");
  const native = {
    status: log.status,
    total_samples: count(log.results?.total_samples ?? log.total_samples, "Native total_samples"),
    completed_samples: count(log.results?.completed_samples, "Native completed_samples"),
  };
  if (records.length === 0 && native.completed_samples > 0) fail("Log claims completed samples but contains none of their records.");
  return {
    input: { schema_version: 1, run: { id: log.eval.run_id, attempt: log.eval.eval_id, scorer, status: log.status }, planned, records },
    native,
  };
}
export function inspectNativeText(logText, rosterText, scorer) {
  const log = parseInput(logText, { maxBytes: MAX_LOG_BYTES, allowNonFinite: true });
  const planned = parseInput(rosterText);
  const normalized = normalizeInspect(log, planned, scorer);
  const result = audit(normalized.input);
  result.summary.native = normalized.native;
  result.summary.adapter = `inspect-ai/${log.eval.packages.inspect_ai} full native JSON dump; no retry selection or native metric recomputation`;
  return result;
}
