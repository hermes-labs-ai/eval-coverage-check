# Eval Coverage Check

[Python package, native .eval support and CI](https://github.com/hermes-labs-ai/eval-coverage-check#install) · Browser and JavaScript bundle 0.4.3

Account for a frozen evaluation roster beside the scores. Inspect a full **Inspect AI 0.3.295, 0.3.297, 0.3.298 or 0.3.299** JSON export locally in the browser or apply the same deterministic accounting in CI. Missing records, missing scorer results, explicit unscored results, errors, duplicate identities and unknown records remain distinct.

This is a coverage check, not a new detector, benchmark, security guarantee or correctness assessment. A complete report can contain failed evaluations. It cannot establish that the roster or scorer is right, explain why a record is missing, or select the correct retry on your behalf.

## Share a review note

Choose **Download review note** after checking a run or comparison. On Node,
put `--markdown` first after the script name to print the note in place of
JSON. For example, run `node check-coverage.mjs --markdown input.json`.
The exit policy stays the same. The Python CLI uses the same flag after its
subcommand.

Review the note before sharing it. Anyone with its link can read the counts
and status. Opening it visits a public page. The counts are in the fragment,
which may remain in browser history. The example uses synthetic records and
omits input hashes and case IDs. For a comparison only the six transition
totals and the hold decision survive. A cancelled run illustrates a hold,
numeric scores stand in for withheld cases and missing rows are absent on
both sides. No claim is made about what caused the original result.

## Try the CLI without Inspect or an account

After extracting the source/CI ZIP, use Node 22 or newer:

```sh
node smoke-demo.mjs
```

The smoke demo invokes the shipped checker on three designed native-shaped controls: complete coverage with a scored failure (checker exit 0), a missing planned record (exit 1), and invalid input with no receipt (exit 2). The demo itself exits zero only if all three controls and the receipt privacy checks pass. It uses no Python, npm install, credentials, or model calls. This is an acceptance example, not an Inspect-generated replay; the pinned native generator below is separate.

## Compare two runs by case

[Try two runs with matching totals](https://hermes-labs-ai.github.io/eval-coverage-check/#compare). Each synthetic run has two correct and two incorrect labels among four comparable cases. One case improves and another regresses. Of six planned cases, one has no record and another has a numeric score in both runs. Expand **Show planned case states locally** and filter for regressions to locate the changed ID and epoch.

To compare your own runs, choose **Compare two runs**, select two full Inspect AI 0.3.295, 0.3.297, 0.3.298 or 0.3.299 dumps and one independently frozen roster, and enter the same scorer key for both. In CI, run the following commands using Node 22 or newer for the checker.

```sh
inspect log dump before.eval > before.json
inspect log dump after.eval > after.json
node check-pair.mjs before.json after.json planned.json compare_answer > pair.json
```

Each log’s recorded `eval.packages.inspect_ai` must be exactly `0.3.295`, `0.3.297`, `0.3.298` or `0.3.299`. The two versions can differ. The receipt reports each version under `before.adapter` and `after.adapter`. The comparison matches each planned ID, its type and epoch regardless of sample order. Verify that the task, dataset and scoring rules are comparable yourself. A matching key alone cannot establish that. The report counts supplied labels without recomputing accuracy or testing significance.

| Count | Meaning |
| --- | --- |
| `ic`, `ci` | Improved from I to C, or regressed from C to I |
| `cc`, `ii` | Correct in both runs, or incorrect in both |
| `missing` | No record on at least one side |
| `withheld` | Both records present, with an error, missing scorer result, unscored result, other score or hold |

A duplicate or unplanned identity or a non-successful run holds the whole comparison. In that case every present pair is withheld. Each side’s coverage counts remain in the receipt. The CLI and browser export only aggregate evidence and file hashes. Case IDs and individual outcomes are available locally in the browser table.

Exit `0` requires two error-free C or I labels for every planned case and no hold. By default, regressions still exit `0`. Missing or withheld cases exit `1`. Unsupported inputs, including samples with non-null `invalidation` in either export, exit `2` with no receipt. File limits apply separately to each dump.

## Stop a build when a case regresses

If two cases trade places, overall accuracy can stay flat. To flag every C → I change, run this step after exporting both logs with the same task and scorer:

```sh
node check-pair.mjs --fail-on-regression before.json after.json planned.json compare_answer > comparison.json
```

A complete comparison with at least one regression exits `3`, even if another case improves. The aggregate receipt is unchanged. Its `status` describes coverage and `ci` counts regressions. Incomplete or held comparisons still exit `1` first, and invalid input exits `2`. An unchanged I label alone does not fail this step. Use the browser’s **Regressed** filter to inspect the cases locally. Check that the runs are comparable and investigate noisy labels before treating a change as a model regression.

## Your first run

Use your existing Inspect AI 0.3.295, 0.3.297, 0.3.298 or 0.3.299 environment to export **one local log**. The official command resolves the native `.eval` format; this utility does not parse ZIP or journal internals.

```sh
inspect log dump run.eval > run.json
```

Open the browser tool, choose `run.json` and your independently frozen roster, enter the exact scorer key, and check coverage. Do not use `--header-only`. Do not derive the roster from the result log. Native JSON exports may contain raw prompts, responses, metadata and secrets: keep that file local.

The roster is a JSON array. Each ID and epoch pair must appear exactly once:

```json
[
  { "id": "case-a", "epoch": 1 },
  { "id": "case-b", "epoch": 1 }
]
```

String `"1"` and integer `1` are different identities. Epochs are positive safe integers; each epoch needs its own planned pair. Numeric IDs must be safe integers. IDs match exactly; no trimming or Unicode normalization is applied. Labels cannot be blank, contain control characters or exceed 200 characters.

## CI: one command after the runner

Node 22 or newer is required. There are no npm dependencies, model calls or network requests in the checker. An Inspect environment is needed only for Inspect's official export command.

```sh
set -o pipefail
inspect log dump run.eval | \
  node check-inspect.mjs --stdin planned.json compare_answer
```

Or inspect an existing local dump:

```sh
node check-inspect.mjs run.json planned.json compare_answer > coverage.json
```

The exported receipt contains counts, checker version and SHA-256 hashes of the exact input bytes. It excludes case IDs, run labels, scorer names, prompts, responses and tracebacks. Native status and sample totals remain separately labeled. Native accuracy and metric policies are not recomputed.

| Exit | Meaning |
| --- | --- |
| `0` | Every planned identity has exactly one score-bearing record without an error, no unplanned or duplicate identities exist, and the native run reports success. Reported evaluation failures can still exist. |
| `1` | Coverage is incomplete or held: missing/unscored/error states, duplicate or unknown identities, or a non-successful native run. |
| `2` | Input, version, schema, size or read error; no report is produced. |

Keep the runner's own pass/fail checks. Exit `0` here is a coverage policy result, not an evaluation pass. Use `pipefail` so an exporter failure cannot be hidden by a pipeline.

## Accounting

Every planned identity belongs to exactly one state. Duplicate planned identities reject the input. Duplicate observed identities are held, and their affected planned identities become ambiguous; the checker never chooses a row. Unknown observed records are held and excluded from the planned denominator. Scores and errors can coexist.

Inspect `C` and `I` values are displayed as producer-reported pass and fail. Numeric, boolean, string, dictionary and list scores are simply **recorded scores**; no threshold or correctness meaning is inferred. `NaN` in the selected score means explicit unscored. A missing score for the selected scorer means no scorer result. `null` or an infinite selected score is rejected as unsupported rather than guessed. Error with score, error with unscored and error without score remain separate.

One input represents one full native log and one scorer. The tool does not combine attempts, select the latest retry, inspect event history for a former score, diagnose the reason for a missing result, or assess metric provenance. Roster correctness is an operator responsibility. The report can be misled by a wrong plan or a falsely labeled export.

## Privacy and limits

The static browser page contains no analytics, third-party scripts, storage writes, model calls or upload endpoint. Its content policy blocks network connections from scripts. Selected files are read in browser memory; Clear removes selected files and rendered results. The page's normal source/style requests still reach its host. The aggregate download omits case IDs and raw content; input hashes can still identify known source files.

Supported native format: **full `inspect log dump` output from Inspect AI 0.3.295, 0.3.297, 0.3.298 or 0.3.299, log format version 2**. Both single and paired checks reject invalidated logs and samples. Raw `.eval`, JSONL and Promptfoo uploads are not supported. Use the official Inspect exporter for `.eval`.

Limits: 20 MiB native dump, 2 MiB roster or normalized input, 10,000 planned cases and 10,000 observed records, at most 40 nested JSON levels. Duplicate JSON keys reject the input. IDs use exact string/integer identity and epochs; unsafe integers and negative-zero IDs are rejected. Bounds intentionally exclude large logs. Use the existing Python Inspect reader for logs outside these browser limits.

For other producers, `check-coverage.mjs input.json` accepts a small explicit normalized contract. This is an advanced interface; users must map states correctly. It does not provide automatic adapters for other frameworks. See `coverage.mjs`'s `EXAMPLE`. The native Inspect flow does not require manual classification.

## Local preview and checks

```sh
python3 build-bundle.py  # optional: rebuild the source-download link locally
python3 -m http.server 8765 --bind 127.0.0.1
# Visit http://127.0.0.1:8765/ — module scripts require HTTP.
node --test coverage.test.mjs pair.test.mjs
```

To check replay navigation at phone width, select **Try two runs with matching totals** and download the review note. Append the link’s `#pair=…` fragment to the local URL above. Run the synthetic comparison, return to the top and choose **Check your own run**. The replay and result should close, leaving the start of the file form in view. Use Back to return to the shared counts.

The browser and native CLI use `inspect-json.mjs` and `coverage.mjs`. Native integration verification must export an actual log with each supported Inspect CLI and use an independently frozen roster; the unit tests' native-shaped inputs are synthetic schema fixtures, not a claim of outside use. `make-native-fixture.py` generates designed mock-model logs for this local replay and requires Inspect AI 0.3.295, 0.3.297, 0.3.298 or 0.3.299.

## Repeated scorer names

A rescore can put a new grade under `match` on one sample and `match1` on another. When a header repeats an effective name (the explicit score name or, by default, the scorer name), versions 0.4.2 and later reject that key and potential numbered variants such as `match1`. The same check applies to either side of a pair. Keep the original log and use a separately scored copy with distinct names. Previously released 0.4.1 downloads predate this guard.

## Source and lineage

Built from Hermes Labs' existing [Inspect missing-score analysis](https://hermes-labs.ai/research/inspect-ai-score-missing-samples), which already provides a Python reader for arbitrary explicit rosters. The new utility is the shared local browser/CI workflow, held anomaly reporting and aggregate export, not the discovery of the coverage distinction. [Inspect's official log documentation](https://inspect.aisi.org.uk/eval-logs.html) specifies the native export command and nonfinite score handling. [Native scoring policy](https://inspect.aisi.org.uk/scoring-policy.html) remains authoritative for the runner's metrics.

Hermes Labs. Source is provided under the MIT license in `LICENSE`.
