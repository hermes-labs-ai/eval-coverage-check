#!/usr/bin/env node
import { markdown } from "./review.mjs";
import { open } from "node:fs/promises";
import { createHash } from "node:crypto";
import { inspectNativeText, INSPECT_VERSIONS, MAX_LOG_BYTES } from "./inspect-json.mjs";
import { MAX_BYTES } from "./coverage.mjs";

async function readFile(path, limit) {
  const file = await open(path, "r");
  try {
    const stat = await file.stat();
    if (!stat.isFile() || stat.size > limit) throw new Error("Expected a regular file within the documented size limit.");
    const buffer = Buffer.alloc(limit + 1);
    let total = 0;
    while (total < buffer.length) {
      const { bytesRead } = await file.read(buffer, total, buffer.length - total, null);
      if (!bytesRead) break;
      total += bytesRead;
    }
    if (total > limit) throw new Error("Input exceeds the documented size limit.");
    return buffer.subarray(0, total);
  } finally { await file.close(); }
}
async function stdin() {
  let length = 0;
  const chunks = [];
  for await (const chunk of process.stdin) {
    length += chunk.length;
    if (length > MAX_LOG_BYTES) throw new Error("Native dump exceeds the 20 MiB limit.");
    chunks.push(chunk);
  }
  return Buffer.concat(chunks);
}
const review = process.argv[2] === "--markdown";
if (review) process.argv.splice(2, 1);
if (process.argv.length !== 5 || ["--help", "-h"].includes(process.argv[2])) {
  console.log(`Usage: node check-inspect.mjs [--markdown] native-dump.json planned.json scorer\n       inspect log dump run.eval | node check-inspect.mjs [--markdown] --stdin planned.json scorer\nRequires a full native JSON dump from Inspect AI ${INSPECT_VERSIONS}. With --markdown, prints a review link containing counts and status instead of JSON. Exit 0: score evidence complete, even if evaluation failures exist; 1: incomplete or held; 2: invalid input/read error. No network, model calls, or npm packages.`);
  process.exit(process.argv.includes("--help") || process.argv.includes("-h") ? 0 : 2);
}
try {
  const log = process.argv[2] === "--stdin" ? await stdin() : await readFile(process.argv[2], MAX_LOG_BYTES);
  const roster = await readFile(process.argv[3], MAX_BYTES);
  const decoder = new TextDecoder("utf-8", { fatal: true });
  const { summary } = inspectNativeText(decoder.decode(log), decoder.decode(roster), process.argv[4]);
  summary.source_log_sha256 = createHash("sha256").update(log).digest("hex");
  summary.roster_sha256 = createHash("sha256").update(roster).digest("hex");
  if (review) process.stdout.write(markdown(summary));
  else console.log(JSON.stringify(summary, null, 2));
  process.exitCode = summary.status === "complete" ? 0 : 1;
} catch (error) {
  console.error(`Coverage input rejected: ${error.code ? `Cannot read input (${error.code}).` : error.message}`);
  process.exitCode = 2;
}
