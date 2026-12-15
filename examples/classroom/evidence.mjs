// Check the synthetic run against its frozen roster with the browser checker. Node 22+, no packages.
import { readFileSync } from "node:fs";
import { inspectNativeText } from "../../browser/inspect-json.mjs";

const read = name => readFileSync(new URL(name, import.meta.url), "utf8");
const logText = read("run.json");
const { summary, details } = inspectNativeText(logText, read("planned.json"), "answer");
const records = new Map(JSON.parse(logText).samples.map(sample => [JSON.stringify([sample.id, sample.epoch]), sample]));

for (const { id, epoch, state } of details) {
  const record = records.get(JSON.stringify([id, epoch]));
  const evidence = !record ? "no record in this log"
    : record.error ? `error: ${record.error.message}`
    : record.scores?.answer ? `score: ${record.scores.answer.value}`
    : "record without a score";
  console.log(`${id.padEnd(13)} ${state.padEnd(20)} ${evidence}`);
}
const { status, planned_cases, record_present_cases, score_without_error_cases, native } = summary;
console.log(`Coverage ${status}: ${planned_cases} planned, ${record_present_cases} with a record, ${score_without_error_cases} with a score and no error`);
console.log(`The run itself reports ${native.status}, with ${native.completed_samples} of ${native.total_samples} samples completed`);
