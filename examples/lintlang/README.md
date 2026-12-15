# Did the scan cover every planned file?

A team checks three instruction files. `handoff/AGENTS.md` tells an agent to retry until success. The next job checks only the other two files and exits successfully. The instruction is unchanged.

Use [check.py](check.py) to compare full LintLang JSON reports against a separately reviewed [list of paths](paths.json). It runs locally with Eval Coverage Check 0.3.0. No model or service is involved.

## Replay the two changes

From the root of this checkout, use Python 3.10 or newer in a virtual environment. Install the pinned releases once. Choose a new output directory.

```sh
python -m pip install eval-coverage-check==0.3.0 lintlang==0.10.0
python examples/lintlang/replay.py reports
```

The [replay](replay.py) runs the released scanner three times with `--format json --fail-on review`. It verifies both comparisons and leaves synthetic reports in `reports/`. The first scan passes the root and review files and fails the handoff file.

| Change | Proposed scan | Comparison with the first scan | Strict exit |
| --- | --- | --- | --- |
| Drop the handoff path from the command | 2 pass, 0 fail | 2 unchanged passes, 1 missing, 0 improvements | 1 |
| Move the retry from handoff to review and reverse the file order | 2 pass, 1 fail | 1 unchanged pass, 1 regression, 1 improvement | 3 |

Run either comparison directly. Each command intentionally exits nonzero.

```sh
python examples/lintlang/check.py examples/lintlang/paths.json reports/before.json reports/narrower.json --cases --fail-on-regression
python examples/lintlang/check.py examples/lintlang/paths.json reports/before.json reports/moved.json --cases --fail-on-regression
```

`--cases` adds positions starting at 1 in the original path list. In the second comparison, position 2 changes from pass to fail (`ci`) and position 3 changes from fail to pass (`ic`). The checker joins on the exact path even when report order changes.

## Check your own job

1. Freeze a JSON array of unique repository-relative file paths before the scan. Keep the plan independent of discovery and of both reports. Use forward slashes and exact case, without a leading `./`, empty path components, `..`, drive prefixes or colons.
2. Run [LintLang](https://github.com/hermes-labs-ai/lintlang) from the repository root. Save the full `--format json` array from one attempt. The GitLab component calls this artifact `lintlang-full.json`. The Code Quality artifact contains only findings and cannot identify clean files. Keep the original job exit status as a separate check.
3. Audit one report with the command below. For a comparison, append the second full report. Keep the scanner version, rules, filters and settings fixed across runs.

```sh
python examples/lintlang/check.py paths.json lintlang-full.json
```

| Exit | Meaning |
| --- | --- |
| 0 | Complete coverage. A complete scan can include failures. |
| 1 | Incomplete evidence or a held run. This takes precedence over a regression. |
| 2 | Invalid input or arguments. No receipt is emitted. |
| 3 | A complete pair has at least one pass-to-fail change and you requested `--fail-on-regression`. |

A file is one case. `PASS` counts as a pass even with low-severity findings. `REVIEW` and `FAIL` count as failures. Input errors, skipped files, partial inspection, missing positive inspection counts and baseline-suppressed findings receive no score. A missing record stays missing. Duplicate or unplanned paths hold the run and withhold every present pair. Review renames and planned scope changes separately.

The report cannot establish which revision or options produced it. It can miss filtering that leaves no trace in the report, changes between two failing states and issues outside the frozen list. It measures file-level outcomes under the review threshold. It cannot prove that a finding was fixed.

## Reuse the normalized run

For one scan, `--normalized` writes schema-v1 JSON **including file paths**. It uses the same coverage exit codes. Keep it and the original reports private. The Python and Node audit commands accept this file.

```sh
python examples/lintlang/check.py examples/lintlang/paths.json reports/before.json --normalized > reports/run.json
eval-coverage-check audit reports/run.json
node browser/check-coverage.mjs reports/run.json
```

The browser form expects native Inspect logs. Use the commands above for normalized JSON. The default receipt omits paths, source excerpts and error text. Review counts and hashes before sharing. Use trusted local files up to 2 MiB each, with at most 10,000 paths or rows and 200 UTF-16 code units per path. Keep real reports outside the repository and web roots.
