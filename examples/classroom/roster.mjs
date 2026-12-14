// Rerun the browser's paired example with two rosters. Node 22+, no packages.
import { compareNativeTexts, pairExample } from "../../browser/pair.mjs";

const { beforeText, afterText, rosterText, scorer } = pairExample();

// Build a second roster from the cases that left a record in either run.
const logged = new Map();
for (const text of [beforeText, afterText]) {
  for (const { id, epoch } of JSON.parse(text).samples) logged.set(JSON.stringify([id, epoch]), { id, epoch });
}

for (const [label, roster] of [
  ["Roster written before the runs:", JSON.parse(rosterText)],
  ["Roster built from the results:", [...logged.values()]],
]) {
  const { summary } = compareNativeTexts(beforeText, afterText, JSON.stringify(roster), scorer);
  const { planned_cases, missing, withheld, cc, ci, ic, ii } = summary;
  console.log(`${label.padEnd(31)} ${planned_cases} planned, ${missing} missing, ${withheld} withheld, ${cc + ci + ic + ii} compared`);
}
