# Eval Coverage Check

**Two evaluations report the same accuracy. Which cases actually changed?**

Built by [Hermes Labs](https://hermes-labs.ai).

[Compare two synthetic runs in your browser](https://hermes-labs-ai.github.io/eval-coverage-check/#compare)

Choose **Try two runs with matching totals**. Four of six cases are comparable. One improved and one regressed. One case is missing from both runs. Both runs scored another case 0.5. The checker withholds that pair because it compares only correct (C) and incorrect (I) labels.

Choose **Try the five-case example**. Of five planned cases, four have records. Only one has a score and no error.

[Check or compare your own Inspect runs](#check-an-inspect-run) · [Catch regressions in CI](#catch-a-regression-even-when-accuracy-stays-flat)

## One pass, one missing case

Try this in an empty folder. It needs [uv](https://docs.astral.sh/uv/getting-started/installation/) and a macOS or Linux shell. To use Homebrew or pip instead, see [Install](#install).

**Expected: exit 1** because only one of two planned cases has a score, even though the source run reports success.

```sh
cat > run.json <<'JSON'
{
  "schema_version": 1,
  "run": {"id": "demo", "attempt": "1", "scorer": "answer", "status": "success"},
  "planned": [{"id": 1, "epoch": 1}, {"id": "1", "epoch": 1}],
  "records": [{"id": 1, "epoch": 1, "outcome": "pass", "error": false}]
}
JSON
uvx eval-coverage-check@0.4.2 audit run.json
echo "exit code: $?"
```

The [input](https://github.com/hermes-labs-ai/eval-coverage-check/blob/main/examples/run.json) deliberately uses two different identifiers, integer `1` and string `"1"`. Only the integer has a score. Here are the key fields from the [exact tested receipt](https://github.com/hermes-labs-ai/eval-coverage-check/blob/main/examples/receipt.json).

```json
{
  "status": "incomplete",
  "run_status": "success",
  "planned_cases": 2,
  "supplied_records": 1,
  "record_present_cases": 1,
  "unambiguous_record_cases": 1,
  "score_without_error_cases": 1,
  "score_with_error_cases": 0
}
```

## Install

With [uv](https://docs.astral.sh/uv/), run the base CLI without installing it. This prints `0.4.2`.

```sh
uvx eval-coverage-check@0.4.2 --version
```

Or, for JSON files on macOS, install the base CLI from the [Hermes Labs Homebrew tap](https://github.com/hermes-labs-ai/homebrew-tap/blob/main/Formula/eval-coverage-check.rb).

```sh
brew install hermes-labs-ai/tap/eval-coverage-check
```

Or install the base CLI in a Python 3.10+ virtual environment.

```sh
python -m pip install eval-coverage-check==0.4.2
```

For native `.eval` files, install the Inspect extra in a separate **Python 3.11+** environment. In 0.4.2 this pins the official Inspect reader to 0.3.297, which reads `.eval` files from 0.3.295 and 0.3.297.

```sh
python -m pip install 'eval-coverage-check[inspect]==0.4.2'
```

After a Homebrew or pip install, run the example above with `eval-coverage-check audit run.json`. The commands below use this shorter form. With uv and JSON files, type `uvx eval-coverage-check@0.4.2` in place of `eval-coverage-check`.

## More examples

[Native Inspect walkthrough](https://github.com/hermes-labs-ai/eval-coverage-check/blob/main/examples/inspect.md) · [Filter regressions in pandas](https://github.com/hermes-labs-ai/eval-coverage-check/blob/main/examples/inspect.md#filter-regressions-in-a-dataframe) · [Download the offline browser and Node CLI](https://github.com/hermes-labs-ai/eval-coverage-check/raw/main/browser/eval-coverage-check.zip)

Inspect AI merged an [Analysis entry](https://github.com/UKGovernmentBEIS/inspect_ai/pull/7341) for Eval Coverage Check.

**Reviewing a change?** [Replay a regression and an improvement that cancel out](https://hermes-labs-ai.github.io/eval-coverage-check/#pair=%7B%22ci%22%3A1%2C%22ic%22%3A1%7D) with synthetic data. Select **Run synthetic comparison**, change one count and run it again. [Make a review note from your own run](#give-a-reviewer-a-runnable-example).

**Teaching evaluation?** Use the same example as a [short class exercise](https://github.com/hermes-labs-ai/eval-coverage-check/blob/main/examples/classroom/README.md) with a slide, timings and expected answers.

**Could missing scores change the winner?** [Compare two runs using five counts](https://hermes-labs-ai-eval-coverage-check.static.hf.space/decision.html) or [replay 540 archived IFEval answers](#why-did-the-same-answers-score-three-points-higher). The calculator works in your browser without logs or case IDs.

**Using Pydantic Evals?** [Catch four changed results at 50%](#can-all-four-checks-change-at-50) or [find a required check missing from 80 passes](#did-the-required-assertion-run).

**Using METR Hawk?** [Find the missing case in a 51-row sample list](https://github.com/hermes-labs-ai/eval-coverage-check/tree/main/examples/hawk_roster). Compare IDs and epochs before interpreting scores.

**Using Phoenix?** [See why a 1/1 retry leaves a four-ticket review open](https://github.com/hermes-labs-ai/eval-coverage-check/tree/main/examples/phoenix_retry).

## Can your cases tell two releases apart?

[LintLang](https://github.com/hermes-labs-ai/lintlang) 0.9.1 and 0.10.0 both accept a clean skill and flag an unlimited retry. Delete one colon from the skill header, changing `name: receipt` to `name receipt`. Only 0.10.0 rejects the malformed YAML in this example.

Run the [three-case experiment](examples/skill_contrast.py) from this checkout with [uv](https://docs.astral.sh/uv/) and Python 3.11. The first run downloads the tools.

```sh
uv run --no-project --python 3.11 --with . python examples/skill_contrast.py
```

Both evaluations are complete. The older release gets two of three cases right and the newer one gets all three. The scanner's `ERROR` on the broken header is a correct answer. The evaluator successfully scored it. If you omit that observation, the planned third case stays visible as missing. This small example isolates one change in behavior and gives no estimate of overall accuracy.

## Did a finding disappear because the scan got narrower?

A LintLang job can pass after it stops scanning the one instruction file that failed. [Check the full scan against a frozen path list](examples/lintlang/README.md) to separate missing files from improvements. A second replay keeps the total at two passes out of three while a failure moves to another file. The example works with LintLang 0.10.0 and Eval Coverage Check 0.3.0.

## Give a reviewer a runnable example

With version 0.4.1 or later, add `--markdown` to `audit`, `inspect` or `pair`.
Run one of these commands with your own files. Omit the option for the usual JSON.

```sh
eval-coverage-check audit --markdown run.json
eval-coverage-check inspect --markdown inspect-log.json planned.json match
eval-coverage-check pair --markdown --fail-on-regression before.json after.json planned.json match
```

Review the printed Markdown before including it in a test report. A single run
[replays the coverage counts](https://hermes-labs-ai.github.io/eval-coverage-check-action/#counts=%7B%22pass%22%3A1%2C%22missing_record%22%3A1%7D).
For two runs the reviewer can edit transition counts and download another
note. The comparison keeps the C/I transitions, missing and withheld totals
and hold decision. It cannot recover the original pairing or per-run results.

The check runs locally and prints to standard output. **Anyone with the link
can read the counts and status.** The note omits IDs, filenames, prompts,
answers, scorer names and input hashes. Opening a link visits the public
replay page. The counts follow the URL fragment marker and may remain in
browser history. Generating a note makes no request and preserves the usual
exit codes, including 1 for the missing-case example.

## Where did the missing cases go?

A successful run can leave an incomplete receipt. Start with the counts in the receipt, then inspect the corresponding records locally.

[See why 40 responses left two pairs unscored](https://github.com/hermes-labs-ai/eval-coverage-check/blob/main/examples/paired-coverage/README.md#how-can-40-responses-leave-two-pairs-unscored). The pair audit reports `states.explicit_unscored=2` even though every response arrived.

| Signal | First check |
| --- | --- |
| `states.missing_record` | Compare the saved plan with the exported IDs and epochs. Preserve the difference between `1` and `"1"`. |
| `states.no_scorer_result` | Check the exact scorer key on a sample that ran. |
| `score_with_error_cases` | Keep the score excluded. Inspect the error and rerun the failed step as a separate attempt. |
| `anomalies.duplicate_identities` | Check whether the export combined attempts. Separate them before comparing runs. |

For a handoff, share a short description with your team. For example, the [sample receipt](https://github.com/hermes-labs-ai/eval-coverage-check/blob/main/examples/receipt.json) supports this report:

> We expected two scores from one attempt. The runner reported success. One record passed and the other was absent. Did the runner skip a case or did the export drop it?

The receipt alone cannot distinguish those causes. Compare the runner's case list with the export before changing the scorer.

If you need help deciding whether a gap should block a release, [send Hermes Labs a brief for a paid review](https://hermes-labs.ai/?lead_origin=eval-coverage#written-brief). Include the runner and version, expected and observed counts, and the decision the gap affects. Keep raw logs, prompts, credentials and case identifiers private. [Scope and terms](https://hermes-labs.ai/services#offer) are agreed before work starts.

## Why did the same answers score three points higher?

We ran EvalScope 1.15.1 twice on the same archived GPT-4 answers. A prompt passes only if it meets every instruction under IFEval’s strict check.

| English tokenizer data | Passed | Failed | Ungraded | Pass rate among graded prompts |
| --- | ---: | ---: | ---: | ---: |
| Unavailable at startup, downloads disabled | 381 | 95 | 64 | 80.04% |
| Restored | 416 | 124 | 0 | 77.04% |

**All 476 paired grades were identical.** Only 35 of the 64 restored prompts passed (54.69%). Omitting that group raised the apparent pass rate by 3.00 percentage points. The 95 graded failures still count in both runs.

[Run the replay](https://github.com/hermes-labs-ai/eval-coverage-check/blob/main/examples/ifeval_replay.py) from the repository root with [uv](https://docs.astral.sh/uv/). It downloads the pinned scorer, public inputs and tokenizer data. It needs no model or API key.

```sh
uv run --no-project examples/ifeval_replay.py
```

[JiahaoTanXX documented the missing grades in EvalScope #2390](https://github.com/modelscope/evalscope/pull/2390). We reproduced the cold and restored conditions with the released scoring adapter and used Eval Coverage Check to pair results by prompt ID. The plan includes the 540 exact prompt matches between [Google’s questions and archived answers](https://github.com/google-research/google-research/tree/26d8ccdab6fec61b5c83ad6327ea8bda9e580288/instruction_following_eval/data). Prompt 2785 differs between files and was excluded before scoring.

**How many of those 64 grades would change the comparison?** In the [calculator](https://hermes-labs-ai-eval-coverage-check.static.hf.space/decision.html), enter 540 planned cases. Use the complete run as the reference (540 scored, 416 passed) and the partial run as the candidate (476 scored, 381 passed). The candidate could finish 35 passes behind or 29 ahead. A win requires at least 36 additional passes. The 35 recovered passes give an exact tie at 416 out of 540.

## Can a partial score beat a complete run?

A candidate passes 16 of 17 graded trials (94.1%). The baseline passes 18 of 20 (90%). Both had the same 20 planned trials. The candidate has three grader errors after retries.

[Try this example in the calculator](https://hermes-labs-ai-eval-coverage-check.static.hf.space/decision.html). Change **Scored after** from 17 to 18 and leave **Passed after** at 16. That records one more failure. The best possible change falls from +1 to 0.

**One more confirmed failure rules out a win.** The candidate can finish anywhere from 16/20 to 19/20. Even if the two remaining trials pass after that failure, the best result is a tie.

| Passes among the three unresolved trials | Candidate on the full plan | Against 18/20 |
| --- | --- | --- |
| 0 or 1 | 80% or 85% | Loses |
| 2 | 90% | Ties |
| 3 | 95% | Wins |

Run the [synthetic comparison](https://github.com/hermes-labs-ai/eval-coverage-check/blob/main/examples/partial_scores.py) from the repository root with [uv](https://docs.astral.sh/uv/). It uses the published checker and needs no model or credentials.

```bash
uv run --no-project examples/partial_scores.py
```

The candidate mirrors the [20-trial test in a Marin proposal](https://github.com/marin-community/marin/blob/967504b799530f4f25c73fba2f518b58d3a4aae0/tests/evaluation/test_task_rollouts.py#L2182-L2243). The baseline is hypothetical. Count one terminal result per trial, even when a grader retries. Keep the three errors visible alongside the graded score.

Use this range for equally weighted binary trials with fixed observed grades. It makes no assumption about why the grades are missing. If your policy counts a model timeout as a failure, score it that way first. Leave genuinely unknown outcomes unresolved. A limit on missing grades can determine whether to publish a partial result. It cannot, by itself, determine which model won.

**Did the model regress, or did the rows move?** In [EleutherAI’s lm-evaluation-harness](https://github.com/EleutherAI/lm-evaluation-harness), a sample’s `doc_id` can be its position in the split. Reverse two rows and compare the same dummy model to itself. Pairing on `doc_id` now suggests one regression and one improvement. Pairing on the planned case IDs shows zero changes.

From this checkout with [uv](https://docs.astral.sh/uv/), run the [local sample replay](https://github.com/hermes-labs-ai/eval-coverage-check/tree/main/examples/lm_eval_pair).

```sh
uv run --python 3.12 examples/lm_eval_pair/replay.py
```

The replay runs lm-eval 0.4.13 twice with `--log_samples`, a synthetic JSON task and no model download. It checks each logged document, prompt and target against a frozen plan before comparing the binary `exact_match` grades. Removing one record from the second log leaves one missing pair and one unchanged failure. The example assumes one filter and one attempt per case. It illustrates a join error in downstream analysis, not a harness scoring defect.

**Was that zero measured?** [Replay seven pairs of Waza trials](https://github.com/hermes-labs-ai/eval-coverage-check/tree/main/examples/waza). An explicit zero, an omitted score and a null all become zero after a round trip through the v0.42.2 reader. Only one supplied a number.

## Check an Inspect run

**Before evaluating**, save the intended IDs and epochs to `planned.json` from the task definition. Keep that file fixed even if the runner stops early. Building the plan from completed samples makes absent cases invisible.

```json
[{"id":"a","epoch":1},{"id":"b","epoch":1}]
```

Use the exact scorer key from the log. Choose one attempt per file. Version 0.4.2 reads logs from Inspect AI 0.3.295 and 0.3.297. Version 0.4.3 adds 0.3.298 and 0.3.299. Any other version exits 2. Until 0.4.3 is on PyPI, check the newer logs with the [browser page](https://hermes-labs-ai.github.io/eval-coverage-check/) or its [ZIP download](https://github.com/hermes-labs-ai/eval-coverage-check/raw/main/browser/eval-coverage-check.zip). Find the version under `eval.packages.inspect_ai` in the log.

**After rescoring, check the names.** In a six-case mock run with Inspect AI 0.3.297, a retry scored only the last case. Appending the same scorer put the new grades under `match` on five cases and `match1` on the last. Counting `match` alone would mix two passes and look complete. See the upstream reports on [retry coverage](https://github.com/UKGovernmentBEIS/inspect_ai/issues/7375) and [score naming](https://github.com/UKGovernmentBEIS/inspect_ai/issues/5863).

Starting in 0.4.2, the checker rejects a repeated score name and its possible numbered variants (exit 2, no receipt). It cannot tell which pass produced each grade. Keep the original log. Use distinct score names or score a separate copy with a single scorer. Check each result against the original roster.

```sh
eval-coverage-check inspect before.eval planned.json match
eval-coverage-check pair before.eval after.eval planned.json match
```

Already have Inspect installed? Export **full** logs with `inspect log dump before.eval > before.json`. Use `before.json` in the same commands with the base package or select it in the browser. Keep dumps local. They can contain prompts, responses, credentials and private metadata.

The [offline demo](https://github.com/hermes-labs-ai/eval-coverage-check/blob/main/examples/inspect.md) runs two real Inspect tasks with scripted answers, a mock model and two scorers. Both runs get one of two answers right.

| Case | Before | After | Receipt |
| --- | --- | --- | --- |
| a | C | I | `ci` 1 regression |
| b | I | C | `ic` 1 improvement |

The pair is **complete**. By default the comparison exits 0 despite the regression. `cc` and `ii` count stable labels. A missing side counts as `missing`. Any other present pair without two error-free C/I labels counts as `withheld`. A hold on either run withholds **all** present pairs. Confirm task, dataset and scorer equivalence yourself.

[Hermes Rubric](https://github.com/hermes-labs-ai/hermes-rubric/blob/main/docs/ADAPTERS.md#inspect-ai-scorer) can score or rescore Inspect logs. To check that optional scorer, run `eval-coverage-check inspect before.eval planned.json hermes_rubric_scorer`. The demo records one 8/10 and one explicit unscored result. Numeric scores count as evidence in single runs. Comparing them requires a scale, direction and meaningful change threshold, so the C/I comparison withholds them.

## Catch a regression even when accuracy stays flat

With version 0.3.0, add this step to CI after exporting the two runs:

```sh
eval-coverage-check pair --fail-on-regression before.json after.json planned.json match > comparison.json
```

In the example above the step exits 3. The receipt still says `complete` because every case has two comparable labels. A stable incorrect answer alone does not trigger the flag. Incomplete or held evidence takes priority and exits 1. Investigate changed labels for scorer noise before attributing a regression to the model.

## Use it in Python

```python
from eval_coverage_check import check, check_inspect, check_pair

receipt = check("examples/run.json")["summary"]
result = check_inspect("before.json", "planned.json", "match")
changes = check_pair("before.json", "after.json", "planned.json", "match")
regressions = [row for row in changes["details"] if row["transition"] == "ci"]
```

File functions return `summary` and roster-ordered `details`. Keep details private. By default the CLI prints only the JSON summary. It includes the checker version and SHA-256 of the original bytes. For pairs each side identifies its adapter and checker. Recheck the same inputs and scorer to reproduce the receipt. Record the scorer separately in your run configuration. Hashes can identify known inputs and do not authenticate a plan.

## CI

Use the [Eval Coverage Check Action](https://github.com/marketplace/actions/eval-coverage-check) on Linux or macOS. Supply a full Inspect AI JSON export, an independently planned roster and the exact scorer key. To upgrade an existing workflow, keep the inputs and replace the action line.

```yaml
- uses: hermes-labs-ai/eval-coverage-check-action@c9e87afa4972c92a11d33785256651be4cdbdfcc # v0.3.1
```

After rescoring, the same key can refer to different scoring passes across samples. [Version 0.3.1](https://github.com/hermes-labs-ai/eval-coverage-check-action/releases/tag/v0.3.1) rejects an ambiguous key before writing a receipt. Keep the original log and use distinct score names or score a separate copy once.

Action v0.3.1 installs checker 0.4.2, which refuses logs from Inspect AI 0.3.298 and 0.3.299. Until 0.4.3 is on PyPI, check those logs with the [browser page](https://hermes-labs-ai.github.io/eval-coverage-check/) or its [ZIP download](https://github.com/hermes-labs-ai/eval-coverage-check/raw/main/browser/eval-coverage-check.zip).

[Try the classroom report](https://github.com/hermes-labs-ai/eval-coverage-check/tree/main/examples/classroom#try-the-same-gap-in-github-actions) for a wrong answer, a crash and a missing record. The [workflow](https://github.com/hermes-labs-ai/eval-coverage-check/blob/main/.github/workflows/classroom.yml) produces a browser link that lets a reviewer replay the counts without the log. Check whether you can share the counts first.

Keep the evaluation's quality check. Add [this GitHub Actions workflow](https://github.com/hermes-labs-ai/eval-coverage-check/blob/main/examples/coverage.yml) for coverage, or run the same command on a trusted local runner.

```sh
eval-coverage-check inspect run.json planned.json match > coverage.json
```

| Exit | Meaning | What to do |
| --- | --- | --- |
| 0 | Complete, including scored failures | Apply your quality policy separately |
| 1 | Incomplete or held | Read `states` and `anomalies`. Inspect local details before selecting a retry |
| 3 | Complete with a C to I change and `--fail-on-regression` | Inspect the regressed cases locally |
| 2 | Invalid or unsupported input, no receipt | Check version, full export, scorer and plan |

A missing record, absent scorer key, explicit unscored value (`NaN`) and sample error stay distinct. A score with an error cannot complete a case. Duplicate observations make that identity ambiguous. They, unknown records and non-success run statuses hold the run. The planned denominator never changes. Duplicate plans, invalidations, null or infinite selected scores and duplicate JSON keys are rejected.

## Can all four checks change at 50%?

A quote contains `USD 10`. A dispatch notice contains `2027-01-15`. Two
Boolean checks look for those exact strings in each answer. Swap the answers
and both customers get the wrong information. Each check still passes once
in two cases, and each case still passes one of two checks.

[Pydantic AI #17772](https://github.com/pydantic/pydantic-ai/issues/17772)
reports that reordering evaluators can hide a change in the baseline diff.
Here is the two-case version in Pydantic Evals 2.81.0. Both trials reverse
the order of `HasPrice` and `HasDate`.

| Trial | Baseline diff on the quote | Results changed by case and check name |
| --- | --- | ---: |
| Keep both answers | `✔✗ → ✗✔` | 0 of 4 |
| Swap the answers | `✔✗` | 4 of 4 |

[Inspect the script](https://github.com/hermes-labs-ai/eval-coverage-check/blob/9f6bac4e6d6e52d98babc3f0a053786d94ec4785/examples/pydantic_groups.py)
or run both trials with uv. The first run downloads the dependencies.
No checkout, model or API key is required.

```sh
uv run --no-project --python 3.12 https://raw.githubusercontent.com/hermes-labs-ai/eval-coverage-check/9f6bac4e6d6e52d98babc3f0a053786d94ec4785/examples/pydantic_groups.py --compare
```

To use the example in a checkout, save the case names before evaluation and
keep the inputs, assertion names and definitions fixed across runs.

```python
from examples.pydantic_groups import compare_assertion

for row in compare_assertion(before, after, ["quote", "dispatch"], "HasPrice"):
    if row["changed"] is None:
        print("Unresolved", row)
    elif row["changed"]:
        print("Changed", row)
```

A missing case, absent assertion or case error leaves the comparison unresolved.
Duplicate or unexpected cases, repeated attempts and report-level evaluator
failures raise an error. The helper compares one named Boolean at a time.
A change of label alone cannot establish that an answer improved.

## Did the required assertion run?

All 80 reported assertions pass. Did every case pass the check called `essential`?
In the last row below, **none of the 20 planned cases returned that check**.
The other four checks per case account for every pass.

| Synthetic run | All assertions passed / observed | Essential passed / observed | Essential confirmed / planned | Example exit |
| --- | ---: | ---: | ---: | ---: |
| `pass` | 100/100 | 20/20 | 20/20 | 0 |
| `fail` | 96/100 | 16/20 | 16/20 | 1 |
| `omit` | 96/96 | 16/16 | 16/20 | 1 |
| `omit-all` | 80/80 | No observations | 0/20 | 1 |

[Inspect the pinned script](https://github.com/hermes-labs-ai/eval-coverage-check/blob/d3c524dfb694357473c99248cc0942f899ad8550/examples/pydantic_groups.py)
before running it with uv. No checkout, model or API key is needed. The first run downloads dependencies.

```sh
uv run --no-project --python 3.12 https://raw.githubusercontent.com/hermes-labs-ai/eval-coverage-check/d3c524dfb694357473c99248cc0942f899ad8550/examples/pydantic_groups.py --required omit-all
```

**Exit 1 is expected.** Change `omit-all` to `pass` for the passing control.
The example adds a policy to the coverage receipt. The base CLI continues to report completeness separately from correctness.

To use that policy in your own test, save the expected case names before evaluation.
Use one attempt per case and require the selected Boolean on every planned case.

```python
from examples.pydantic_groups import required_assertion

plan = [case.name for case in dataset.cases]  # unique, explicit names
report = dataset.evaluate_sync(task)
result = required_assertion(report, plan, "essential")
if not result["met"]:
    raise AssertionError(result)
```

The function lives in the example script. It counts false values, missing assertions,
absent cases and errors separately. Even a true result accompanied by a case evaluator
error stays unconfirmed. Repeats, duplicate or unexpected cases and report evaluator
failures raise an error. A missing result alone cannot tell you why it is missing.

The script uses Pydantic Evals 2.81.0 and Eval Coverage Check 0.3.0. It computes the pooled
counts directly. The [upstream pooled gate](https://github.com/pydantic/pydantic-ai/blob/68c8b26cb2b41947eeb78e33d340fe6dac650117/pydantic_evals/pydantic_evals/reporting/__init__.py#L447-L453)
is newer than 2.81.0. At that revision, `assert_passed()` accepted the two omission runs
and rejected the four explicit failures at its default threshold. With no Boolean assertions
of any name, it rejected the empty pool.

## Did task failures change the pass rate by language?

All five completed assertions pass. Two more tasks time out before the evaluator runs.
The [local Pydantic Evals example](https://github.com/hermes-labs-ai/eval-coverage-check/blob/main/examples/pydantic_groups.py) keeps all seven planned cases in view.

| Language | Planned | Task errors | Passed / observed | Confirmed passes / planned |
| --- | ---: | ---: | ---: | ---: |
| English | 4 | 0 | 4/4 | 4/4 |
| Spanish | 3 | 2 | 1/1 | 1/3 |
| Pooled | 7 | 2 | 5/5 | 5/7 |

From the source checkout, run `uv run --no-project examples/pydantic_groups.py`.
The script pins Pydantic Evals 2.81.0 and Eval Coverage Check 0.3.0. It uses synthetic cases and needs no API key.

Pooling cases gives 71.4% confirmed passes. Giving each language equal weight gives 66.7%.
The 66.7 percentage point gap in confirmed rates comes entirely from timeouts. The two missing answers have unknown quality.

To check your own single-attempt report, save unique case names and language labels before running the task.
Pass that roster and one boolean assertion name to `by_language`. Each case must carry matching
`metadata["language"]`. The example withholds results from cases with evaluator errors, counts task errors
separately and keeps absent cases in the plan. It hides the gap if any group has fewer than three planned
cases by default. This illustrative cutoff makes no statistical guarantee.

## Can 90% coverage miss a whole language?

[Compare two reports on one page (PDF)](https://github.com/hermes-labs-ai/eval-coverage-check/blob/main/docs/worksheets/Which-language-was-missed.pdf).
Both synthetic runs scored 27 of 30 cases and passed 24. One scored every language.
The other missed all three Sheng cases. Its pass rate for Sheng is unknown.

[Download the offline workbook (XLSX)](https://raw.githubusercontent.com/hermes-labs-ai/eval-coverage-check/main/docs/worksheets/Language-coverage.xlsx).
In **Try counts**, change the Sheng row to 3 scored and 0 passed. Overall coverage reaches
100%, while the pass rate among scored cases falls from 88.9% to 80%.
The 80% coverage floor in this exercise is illustrative. Each case belongs to one group.
Use aggregate counts only. Check the original roster for duplicate or missing IDs first.

## Which cases did both Pydantic Evals runs score?

A judge times out on a different case in each run. The reported mean rises from 0.333 to 0.667. **Only 2 of 4 planned cases have scores in both runs.** Their scores stay at 0 and 1, so the mean on those same cases stays at 0.5.

[Guía breve en español](https://github.com/hermes-labs-ai/eval-coverage-check/blob/main/docs/es/pydantic-evals-overlap.md)

Run the [four-case example](https://github.com/hermes-labs-ai/eval-coverage-check/blob/main/examples/pydantic_overlap.py) from the source checkout with [uv](https://docs.astral.sh/uv/). It installs Pydantic Evals 2.81.0 and Eval Coverage Check 0.3.0 in an isolated environment. The example uses a local evaluator and synthetic timeouts. No API key or model is needed.

```sh
uv run --no-project examples/pydantic_overlap.py
```

| Case | Before | After | Included in paired mean |
| --- | --- | --- | --- |
| a | 0 | Timeout | No |
| b | 0 | 0 | Yes |
| c | 1 | 1 | Yes |
| d | Timeout | 1 | No |

To check your own two reports in the same environment, supply names from the original dataset before either run. Verify that each name still denotes the same inputs and that the score has the same meaning.

```python
from examples.pydantic_overlap import paired_coverage

counts = paired_coverage(before, after, planned_names, "judge")
print(counts["paired"], "of", counts["planned"], "cases paired")
```

This example compares one numeric score per case. It excludes a case from a side if **any** evaluator failed there, even when another evaluator returned a score. A missing score key also excludes that side, so check the spelling. With no overlap, paired means and the change count are null. The helper rejects repeats, duplicate or unplanned names, task failures and report-level evaluator failures. It counts exact score changes without estimating significance. A paired mean describes only the overlap.

Inspired by the [paired coverage question in Pydantic AI](https://github.com/pydantic/pydantic-ai/issues/11257#issuecomment-7659673881).

## Can the same reported gain hide opposite changes?

A refund assistant appears to improve from 25% to 50% in both synthetic comparisons below. Each run scores four of six planned cases. Only A and B have scores in both runs. Read each column as one fixed case. A dash means a missing grade.

| Comparison | Run | A | B | C | D | E | F | All scored | A and B |
|---|---|---|---|---|---|---|---|---|---|
| Loss | Before | 1 | 0 | 0 | 0 | – | – | 1/4 | 1/2 |
| Loss | After | 0 | 0 | – | – | 1 | 1 | 2/4 | 0/2 |
| Gain | Before | 0 | 0 | 1 | 0 | – | – | 1/4 | 0/2 |
| Gain | After | 1 | 0 | – | – | 1 | 0 | 2/4 | 1/2 |

Select **Gaps in both runs** in the [calculator](https://hermes-labs-ai-eval-coverage-check.static.hf.space/decision.html). Both comparisons could finish anywhere from one fewer pass to three more passes across all six cases. Use the table above to see what changed on the shared cases. The aggregate counts alone cannot tell you.

[Replay both controls](https://github.com/hermes-labs-ai/eval-coverage-check/blob/8996c57a6b8b2472dcbc52d5cd2ba0121ff2d5a3/examples/paired_controls.py) from a source checkout with Python 3.12 and uv.

```sh
uv run --no-project examples/paired_controls.py
```

The script runs four reports each in Pydantic Evals 2.81.0 and Inspect AI 0.3.297. It injects evaluator timeouts in Pydantic and solver timeouts in Inspect with scoring on error off. It uses a mock model and needs no API key. After dependency installation, the replay can run offline.

A release report that shows only the two means, the scored counts and even the overlap count gives identical evidence for both comparisons. Check that it also distinguishes the loss on A from the gain on A. Neither comparison settles the direction across all six cases. For each comparison, filling the four missing binary grades gives one possible loss, four ties and eleven gains. Those counts describe possibilities, not probabilities.

## Other producers and limits

- [Promptfoo replay](https://github.com/hermes-labs-ai/eval-coverage-check/tree/main/examples/promptfoo) shows one real Echo assertion failure and a separately missing case. It is scoped to that suite.
- For a custom producer, pass a dictionary matching [schema 1](https://github.com/hermes-labs-ai/eval-coverage-check/blob/main/examples/run.json) to `eval_coverage_check.audit` or save it for `audit`. Supply a run ID, attempt and scorer as strings. Optional `status` is `success`, `started`, `error` or `cancelled`. Omission reports `not_supplied`. Each observed record needs `id`, `epoch`, boolean `error` and one `outcome` of `pass`, `fail`, `scored`, `unscored` or `no_scorer_result`. Split providers, prompts, attempts and scorers before matching. In-memory audit has no source file hash.
- Inspect log format 2 from Inspect AI 0.3.295, 0.3.297, 0.3.298 or 0.3.299 only. Each was tested with real logs made with Inspect’s mock model. Version 0.4.2 and earlier refuse logs from 0.3.298 and 0.3.299. Full dumps and native archives are limited to 20 MiB each, including expanded archive contents. Plans and normalized files are limited to 2 MiB. Maximum 10,000 planned cases and 10,000 observations, 40 JSON nesting levels. Use positive integer epochs and exact nonblank text or safe integer IDs. Use strings for large identifiers. Negative zero is rejected.
- Inputs stay local. No model calls, uploads or service required. An agent with shell access can already request the aggregate JSON and inspect the exit code. A separate MCP server would add a file access boundary without improving that workflow.

## Source and verification

The original MIT browser tool and [earlier Python reader](https://hermes-labs.ai/research/inspect-ai-score-missing-samples) inform this package. This repository maintains the browser bundle and Python implementation together. [Differential tests](https://github.com/hermes-labs-ai/eval-coverage-check/blob/main/tests/test_parity.py) check JSON receipts, hashes and exit codes across both runtimes.

[Contributing](https://github.com/hermes-labs-ai/eval-coverage-check/blob/main/CONTRIBUTING.md) · [Security](https://github.com/hermes-labs-ai/eval-coverage-check/blob/main/SECURITY.md) · [MIT license](https://github.com/hermes-labs-ai/eval-coverage-check/blob/main/LICENSE) · [Sponsor Hermes Labs](https://github.com/sponsors/hermes-labs-ai)
