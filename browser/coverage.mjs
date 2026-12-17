/** Eval Coverage Check: deterministic accounting, not an evaluation of correctness. */
export const VERSION = "0.4.2.dev1";
export const MAX_BYTES = 2 * 1024 * 1024;
export const MAX_CASES = 10000;
const OUTCOMES = ["pass", "fail", "scored", "unscored", "no_scorer_result"];
export const STATES = ["pass", "fail", "scored", "explicit_unscored", "no_scorer_result", "error_with_score", "error_with_unscored", "error_without_score", "missing_record", "ambiguous_record"];

export class InputError extends Error {
  constructor(message) { super(message); this.name = "InputError"; }
}
function reject(message) { throw new InputError(message); }
function object(value, location, required, optional = []) {
  if (value === null || typeof value !== "object" || Array.isArray(value)) reject(`${location}: expected an object.`);
  const keys = Object.keys(value);
  if (required.some(key => !Object.hasOwn(value, key)) || keys.some(key => ![...required, ...optional].includes(key))) {
    reject(`${location}: expected only ${required.join(", ")}${optional.length ? `; optional ${optional.join(", ")}` : ""}.`);
  }
}
function label(value, location) {
  if (typeof value !== "string" || !value.trim() || value.length > 200 || /[\u0000-\u001f\u007f]/u.test(value)) reject(`${location}: expected nonblank text, at most 200 characters, without control characters.`);
}
function identity(row, location) {
  if (typeof row.id === "string") label(row.id, `${location}.id`);
  else if (!Number.isSafeInteger(row.id) || Object.is(row.id, -0)) reject(`${location}.id: expected text or a safe integer (not negative zero).`);
  if (!Number.isSafeInteger(row.epoch) || row.epoch < 1) reject(`${location}.epoch: expected a positive safe integer.`);
  return JSON.stringify([typeof row.id, row.id, row.epoch]);
}

/** Strict JSON parser. Reject duplicate object keys rather than silently replacing them. */
export function parseInput(text, { maxBytes = MAX_BYTES, allowNonFinite = false } = {}) {
  if (typeof text !== "string") reject("Input must be JSON text.");
  if (new TextEncoder().encode(text).length > maxBytes) reject("Input exceeds the supported size limit.");
  let pos = 0;
  const ws = () => { while (/[ \t\r\n]/u.test(text[pos] || "") && pos < text.length) pos++; };
  function string() {
    const start = pos++;
    while (pos < text.length) {
      const c = text[pos++];
      if (c === "\\") { pos++; continue; }
      if (c === '"') {
        try { return JSON.parse(text.slice(start, pos)); } catch { reject("Invalid JSON string."); }
      }
    }
    reject("Unterminated JSON string.");
  }
  function value(depth = 0) {
    if (depth > 40) reject("JSON nesting exceeds 40 levels.");
    ws();
    const c = text[pos];
    if (c === '"') return string();
    if (c === "{" || c === "[") {
      const isObject = c === "{";
      const result = isObject ? Object.create(null) : [];
      const keys = new Set();
      const close = isObject ? "}" : "]";
      pos++; ws();
      if (text[pos] === close) { pos++; return result; }
      for (;;) {
        ws();
        let key;
        if (isObject) {
          if (text[pos] !== '"') reject("Invalid JSON object key.");
          key = string();
          if (keys.has(key)) reject("Duplicate JSON object key; input is ambiguous.");
          keys.add(key); ws();
          if (text[pos++] !== ":") reject("Invalid JSON object separator.");
        }
        const item = value(depth + 1);
        if (isObject) result[key] = item; else result.push(item);
        ws();
        if (text[pos] === close) { pos++; return result; }
        if (text[pos++] !== ",") reject("Invalid JSON collection separator.");
      }
    }
    if (allowNonFinite) {
      const special = /^(?:NaN|-?Infinity|-?Inf)/u.exec(text.slice(pos));
      if (special) { pos += special[0].length; return special[0] === "NaN" ? NaN : special[0].startsWith("-") ? -Infinity : Infinity; }
    }
    const match = /^(?:true|false|null|-?(?:0|[1-9]\d*)(?:\.\d+)?(?:[eE][+-]?\d+)?)/u.exec(text.slice(pos));
    if (!match) reject("Invalid JSON value.");
    pos += match[0].length;
    return JSON.parse(match[0]);
  }
  const result = value(); ws();
  if (pos !== text.length) reject("Unexpected text after JSON value.");
  return result;
}

export function audit(input) {
  object(input, "input", ["schema_version", "run", "planned", "records"]);
  if (input.schema_version !== 1) reject("schema_version must be 1.");
  object(input.run, "run", ["id", "attempt", "scorer"], ["status"]);
  for (const key of ["id", "attempt", "scorer"]) label(input.run[key], `run.${key}`);
  if (Object.hasOwn(input.run, "status") && !["success", "error", "cancelled", "started"].includes(input.run.status)) reject("run.status: expected success, error, cancelled or started.");
  if (!Array.isArray(input.planned) || !input.planned.length || input.planned.length > MAX_CASES) reject("planned must contain 1 to 10,000 cases; an empty plan cannot establish coverage.");
  if (!Array.isArray(input.records) || input.records.length > MAX_CASES) reject("records must contain at most 10,000 records.");
  const planned = new Map();
  input.planned.forEach((row, index) => {
    object(row, `planned[${index}]`, ["id", "epoch"]);
    const key = identity(row, `planned[${index}]`);
    if (planned.has(key)) reject(`planned[${index}]: duplicate planned identity.`);
    planned.set(key, row);
  });
  const observed = new Map();
  let unknown = 0;
  input.records.forEach((row, index) => {
    object(row, `records[${index}]`, ["id", "epoch", "outcome", "error"]);
    const key = identity(row, `records[${index}]`);
    if (!OUTCOMES.includes(row.outcome)) reject(`records[${index}].outcome: expected ${OUTCOMES.join(", ")}.`);
    if (typeof row.error !== "boolean") reject(`records[${index}].error: expected an explicit boolean.`);
    if (!planned.has(key)) unknown++;
    const rows = observed.get(key) || [];
    rows.push(row); observed.set(key, rows);
  });
  const states = Object.fromEntries(STATES.map(key => [key, 0]));
  let duplicateIdentities = 0;
  let duplicateExtraRecords = 0;
  for (const rows of observed.values()) if (rows.length > 1) {
    duplicateIdentities++;
    duplicateExtraRecords += rows.length - 1;
  }
  const details = [];
  for (const [key, row] of planned) {
    const rows = observed.get(key) || [];
    let state;
    if (!rows.length) state = "missing_record";
    else if (rows.length > 1) state = "ambiguous_record";
    else {
      const sample = rows[0];
      if (sample.error) {
        state = sample.outcome === "unscored" ? "error_with_unscored" : sample.outcome === "no_scorer_result" ? "error_without_score" : "error_with_score";
      } else state = sample.outcome === "unscored" ? "explicit_unscored" : sample.outcome;
    }
    states[state]++;
    details.push({ id: row.id, epoch: row.epoch, state });
  }
  const scoreWithoutError = states.pass + states.fail + states.scored;
  const scoreWithError = states.error_with_score;
  const recordsPresent = input.planned.length - states.missing_record;
  const held = unknown > 0 || duplicateIdentities > 0 || (input.run.status !== undefined && input.run.status !== "success");
  const status = held ? "held" : scoreWithoutError === input.planned.length ? "complete" : "incomplete";
  const summary = {
    report_schema_version: 1,
    checker: `hermes-eval-coverage/${VERSION}`,
    status,
    run_status: input.run.status ?? "not_supplied",
    planned_cases: input.planned.length,
    supplied_records: input.records.length,
    record_present_cases: recordsPresent,
    unambiguous_record_cases: recordsPresent - states.ambiguous_record,
    score_without_error_cases: scoreWithoutError,
    score_with_error_cases: scoreWithError,
    states,
    anomalies: { unknown_records: unknown, duplicate_identities: duplicateIdentities, duplicate_extra_records: duplicateExtraRecords },
    boundary: "Coverage accounting only. Outcomes are supplied by the producer. No correctness, safety, or accuracy determination. One run, attempt, and scorer per input; attempts must not be merged. Export excludes case IDs, run metadata, and raw content.",
  };
  return { summary, details };
}

export function inspectText(text) { return audit(parseInput(text)); }

export const EXAMPLE = {
  schema_version: 1,
  run: { id: "synthetic-demo", attempt: "1", scorer: "compare_answer" },
  planned: ["answered", "judge-no-score", "grader-unscored", "solver-error", "not-run"].map(id => ({ id, epoch: 1 })),
  records: [
    { id: "answered", epoch: 1, outcome: "pass", error: false },
    { id: "judge-no-score", epoch: 1, outcome: "no_scorer_result", error: false },
    { id: "grader-unscored", epoch: 1, outcome: "unscored", error: false },
    { id: "solver-error", epoch: 1, outcome: "no_scorer_result", error: true },
  ],
};
