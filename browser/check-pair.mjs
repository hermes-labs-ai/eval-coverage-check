#!/usr/bin/env node
import { constants } from "node:fs";
import { markdown } from "./review.mjs";
import { open } from "node:fs/promises";
import { createHash } from "node:crypto";
import { InputError, MAX_BYTES } from "./coverage.mjs";
import { INSPECT_VERSIONS, MAX_LOG_BYTES } from "./inspect-json.mjs";
import { compareNativeTexts } from "./pair.mjs";

const usage = `Usage: node check-pair.mjs [--markdown] [--fail-on-regression] before.json after.json planned.json scorer
Supply two full JSON dumps from Inspect AI ${INSPECT_VERSIONS} (20 MiB each) and one independent roster (2 MiB).
Outputs aggregate counts and input SHA-256 hashes. With --markdown, prints a review link containing counts and status instead. No network or model calls.
Exit 0 for complete C/I coverage, by default, even with changes or I labels.
With --fail-on-regression, complete coverage with any C to I change exits 3.
Exit 1 for incomplete coverage or a hold. Exit 2 for invalid input or a read error.`;

async function readInput(path, limit, label) {
  try {
    const file = await open(path, constants.O_RDONLY | constants.O_NONBLOCK);
    try {
      const stat = await file.stat();
      if (!stat.isFile() || stat.size > limit) throw new InputError("Unsupported input file.");
      const bytes = Buffer.alloc(stat.size + 1);
      let total = 0;
      while (total < bytes.length) {
        const { bytesRead } = await file.read(bytes, total, bytes.length - total, null);
        if (!bytesRead) break;
        total += bytesRead;
      }
      if (total !== stat.size) throw new InputError("Input size changed.");
      const data = bytes.subarray(0, total);
      return {
        text: new TextDecoder("utf-8", { fatal: true }).decode(data),
        hash: createHash("sha256").update(data).digest("hex"),
      };
    } finally { await file.close(); }
  } catch {
    throw new InputError(`${label} must be a readable, regular UTF-8 file within ${limit / 1024 / 1024} MiB.`);
  }
}

const args = process.argv.slice(2);
const review = args[0] === "--markdown";
if (review) args.shift();
const strict = args[0] === "--fail-on-regression";
if (strict) args.shift();
if (args.length === 1 && ["--help", "-h"].includes(args[0])) {
  console.log(usage);
} else if (args.length !== 4) {
  console.error(usage);
  process.exitCode = 2;
} else {
  try {
    const before = await readInput(args[0], MAX_LOG_BYTES, "Before log");
    const after = await readInput(args[1], MAX_LOG_BYTES, "After log");
    const roster = await readInput(args[2], MAX_BYTES, "Roster");
    const { summary } = compareNativeTexts(before.text, after.text, roster.text, args[3]);
    summary.before_log_sha256 = before.hash;
    summary.after_log_sha256 = after.hash;
    summary.roster_sha256 = roster.hash;
    if (review) process.stdout.write(markdown(summary));
    else console.log(JSON.stringify(summary, null, 2));
    // Missing or held evidence takes priority over any observed regression.
    if (summary.status !== "complete") process.exitCode = 1;
    else if (strict && summary.ci > 0) process.exitCode = 3;
  } catch (error) {
    console.error(error instanceof InputError ? error.message : "Could not compare the supplied inputs.");
    process.exitCode = 2;
  }
}
