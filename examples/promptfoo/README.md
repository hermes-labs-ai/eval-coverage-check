# Find a missing Promptfoo case

The [frozen plan](planned.json) has three cases. The [suite](promptfooconfig.yaml)
sends only two to Promptfoo's Echo provider. One catalog passes the JSON schema
and one fails it. The failure has a grade. The third case has no result at all.

For a full run from prompt checks to cited grades, try the
[three-stage support handoff replay](workflow/README.md). It restores the
missing case and fixes the failed handoff in separate runs.

With Eval Coverage Check installed, run these commands from this directory.
The example uses Node 24 and Promptfoo 0.127.0. The install step downloads the
runner. The evaluation needs no model or credentials.

```sh
(
  set -eu
  work=$(mktemp -d)
  export PROMPTFOO_DISABLE_TELEMETRY=1 PROMPTFOO_DISABLE_UPDATE=1
  export PROMPTFOO_FAILED_TEST_EXIT_CODE=100
  export PROMPTFOO_CONFIG_DIR="$work/config" PROMPTFOO_LOG_DIR="$work/logs"
  runner=0
  npm install --prefix "$work/runner" --ignore-scripts --no-audit --no-fund promptfoo@0.127.0
  "$work/runner/node_modules/.bin/promptfoo" eval --config promptfooconfig.yaml \
    --no-cache --max-concurrency 1 --output "$work/run.json" || runner=$?
  test "$runner" -eq 100
  coverage=0
  python3 check.py "$work/run.json" planned.json > "$work/receipt.json" || coverage=$?
  test "$coverage" -eq 1
  cat "$work/receipt.json"
  python3 - "$work/receipt.json" <<'PYTHON'
import json, sys
with open(sys.argv[1]) as file:
    receipt = json.load(file)
assert receipt["status"] == "incomplete" and receipt["planned_cases"] == 3
assert [receipt["states"][k] for k in ("pass", "fail", "missing_record")] == [1, 1, 1]
PYTHON
  printf 'Local replay directory: %s\n' "$work"
)
```

Expect `incomplete`, three planned cases, two scores without errors and one
`missing_record`. Promptfoo's exit 100 is the assertion failure. The checker's
exit 1 flags the missing case. To see complete coverage despite that failure,
add a third test with `case_id: not_run` and a valid catalog to a copy of the
suite, rerun against the same plan and expect checker exit 0.

This example adapts the [Hermes Labs replay](https://hermes-labs.ai/research/examples/evaluation-coverage-replay.zip)
using the [CLI JSON export](https://www.promptfoo.dev/docs/configuration/outputs/#json-output).
Keep the export local. The receipt includes hashes of both inputs. The script
accepts at most 2 MiB per file. The export supplies no separate run status here.

The mapping assumes one fresh CLI run, one Echo provider, one catalog prompt,
one `is-json` assertion and one repetition (epoch 1). Each string `vars.case_id`
must agree with its test case. Unknown or repeated identities hold the result.
Missing grades, execution errors and inconsistent grade totals reject the export
(exit 2). For a different suite, define the scorer and freeze all relevant
identity dimensions before running. Never merge retries or match by row number.
