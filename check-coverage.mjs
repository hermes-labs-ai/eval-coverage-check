#!/usr/bin/env node
import { markdown } from "./review.mjs";
import { open } from "node:fs/promises";
import { createHash } from "node:crypto";
import { inspectText, MAX_BYTES } from "./coverage.mjs";

const review = process.argv[2] === "--markdown";
if (review) process.argv.splice(2, 1);
if (process.argv.length !== 3 || ["--help", "-h"].includes(process.argv[2])) {
  console.log("Usage: node check-coverage.mjs [--markdown] input.json\n       node check-coverage.mjs [--markdown] --stdin\nWrites an aggregate JSON report to stdout. With --markdown, prints a review link containing counts and status instead of JSON. Exit 0: score evidence complete (evaluation failures may exist); 1: incomplete or held; 2: invalid input or read error. One run/attempt/scorer per file. No network or npm dependencies.");
  process.exit(process.argv.length === 3 ? 0 : 2);
}
let file;
try {
  let bytes;
  if (process.argv[2] === "--stdin") {
    const chunks = [];
    let total = 0;
    for await (const chunk of process.stdin) {
      total += chunk.length;
      if (total > MAX_BYTES) throw new Error("Input exceeds the 2 MiB limit.");
      chunks.push(chunk);
    }
    bytes = Buffer.concat(chunks);
  } else {
    file = await open(process.argv[2], "r");
    const stat = await file.stat();
    if (!stat.isFile() || stat.size > MAX_BYTES) throw new Error("Input must be a regular file, at most 2 MiB.");
    // Bounded read also handles a file growing after stat. No special-device reads.
    const buffer = Buffer.alloc(MAX_BYTES + 1);
    let total = 0;
    while (total < buffer.length) {
      const { bytesRead } = await file.read(buffer, total, buffer.length - total, null);
      if (!bytesRead) break;
      total += bytesRead;
    }
    if (total > MAX_BYTES) throw new Error("Input exceeds the 2 MiB limit.");
    bytes = buffer.subarray(0, total);
  }
  const text = new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  const { summary } = inspectText(text);
  summary.source_sha256 = createHash("sha256").update(bytes).digest("hex");
  if (review) process.stdout.write(markdown(summary));
  else console.log(JSON.stringify(summary, null, 2));
  process.exitCode = summary.status === "complete" ? 0 : 1;
} catch (error) {
  // Input validation messages contain locations, not submitted values or paths.
  const message = error.code ? `Cannot read input (${error.code}).` : error.message;
  console.error(`Coverage input rejected: ${message}`);
  process.exitCode = 2;
} finally { await file?.close(); }
