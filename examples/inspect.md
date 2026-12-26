# Find a regression behind unchanged accuracy

Both Inspect runs get one of two cases right. Compare the cases and you’ll find that **both answers changed**. On the same logs a second scorer, Hermes Rubric, returns only one numeric score per run. The two scorers need separate coverage checks.

**Does a correct reply mean the order went through?** [Check answers and order records separately](#check-answers-and-order-records-separately) in one run.

## Reproduce locally

From the repository root, in a fresh Python 3.12 virtual environment, run the following commands. Use a new destination directory each time.

```sh
python -m pip install '.[inspect]' 'inspect-ai==0.3.297' 'hermes-rubric[inspect]==1.3.1'
python examples/inspect_demo.py demo --verify
```

After installation the [demo](inspect_demo.py) runs without credentials or remote model calls. It writes `planned.json` **before** running either task, then uses Inspect’s mock model, scripted answers and two real scorers. A local backend supplies fixed evidence and scores to exercise the [Hermes Rubric adapter](https://github.com/hermes-labs-ai/hermes-rubric/blob/main/docs/ADAPTERS.md#inspect-ai-scorer). This setup tests the scoring and logging path. It makes no claim about grader quality.

`--verify` runs the installed CLI and checks its exit codes and receipts. To inspect those receipts yourself, run the commands below.

## Compare correct and incorrect answers

```sh
eval-coverage-check pair demo/before.eval demo/after.eval demo/planned.json match
```

| Planned ID | Epoch | Before | After | Transition |
| --- | --- | --- | --- | --- |
| a | 1 | C | I | Regression (`ci`) |
| b | 1 | I | C | Improvement (`ic`) |

The receipt reports `ci=1`, `ic=1`, `missing=0` and `withheld=0`. Exit **0** means both cases had comparable labels. If a regression should block your release, apply that policy separately to `ci`.

## Filter regressions in a DataFrame

After running the demo, install `pandas==3.1.2` in the same Python 3.12 environment.
Start a Python session at the repository root and run this example.

```python
from examples.inspect_frame import comparison_frame

cases = comparison_frame("demo/before.eval", "demo/after.eval", "demo/planned.json", "match")
regressions = cases[cases.delta == -1]
unresolved = cases[cases.delta.isna()]
print(cases)
```

Open `cases` in a DataFrame viewer or filter it in Python. Case `a` regressed
(−1) and case `b` improved (+1). Zero means an unchanged C/I result.
Check `unresolved` before interpreting any totals. The [example](inspect_frame.py)
leaves the change blank for missing pairs, numeric grades and other withheld
results. A held comparison suppresses every delta. Avoid summing the column
without checking coverage because pandas can skip missing values.

The planned roster sets the order and keeps cases missing from both logs.
Use `id`, `id_type` and `epoch` together when looking up a row. The table
includes local case identifiers. Keep it private and share the CLI summary
if you need an aggregate receipt.

## Check a numeric scorer

```sh
eval-coverage-check inspect demo/before.eval demo/planned.json hermes_rubric_scorer
```

Expect exit **1** and `status=incomplete`. Inspect completed both samples. Rubric produced an 8/10 assessment for the answer **blue**. The scripted grader raised an error on **red** and the adapter’s `fail_on_error=False` recorded an explicit unscored result. The receipt counts `states.scored=1` and `states.explicit_unscored=1`. No threshold converts 8 into a pass. Pair comparisons with this scorer would withhold both cases.

In a real run, freeze the intended IDs and epochs independently of the logs and keep the scorer settings comparable. Select the exact key in the sample’s `scores` mapping. Rubric is optional. Its detailed assessment and evidence coverage remain in the local score metadata.

### How many cases kept a score?

Both runs scored one of two cases. Did they score the same case?

```sh
python examples/coverage_note.py demo/before.eval demo/after.eval demo/planned.json hermes_rubric_scorer
```

| Coverage | Cases |
| --- | ---: |
| Scored in both runs | 0 |
| Scored before only | 1 |
| Scored after only | 1 |
| Scored in neither | 0 |

**No case has two grades to compare.** Exit **1** is expected. The two 8s came from different cases. Check the grader error on each red answer locally. Fix the grading failure and rescore the saved answers against the original plan before comparing grades.

The [local script](coverage_note.py) prints a Markdown note with counts and a next step. It counts a zero or an incorrect answer as scored and excludes samples with errors. A held comparison suppresses the breakdown. Review the counts before sharing, especially for small groups. Keep IDs, prompts and logs private.

If a release depends on this gap, [request a written quote for a paid coverage review](https://hermes-labs.ai/?lead_origin=eval-coverage#written-brief). Include the runner version, the counts you can share and the decision you need to make.

For a separate exercise with synthetic JSON responses, [find the one response that would restore a pair after three schema failures](paired-coverage/README.md#how-can-40-responses-leave-two-pairs-unscored).

## Inspect individual cases in the browser

```sh
inspect log dump demo/before.eval > demo/before.json
inspect log dump demo/after.eval > demo/after.json
```

Open [Compare two runs](https://hermes-labs.ai/research/examples/eval-coverage-check/index.html#compare), select both full JSON exports and `demo/planned.json`, then enter `match`. Expand **Show planned case states locally**. Keep real logs and exports private because they can include prompts, model responses and scorer metadata.

## Check answers and order records separately

A member asks for a replacement card only if there’s no order in progress. The agent says the existing order is still open. The queue shows a second order, R53. Which check caught the duplicate?

[Replay the fulfilment counts in your browser](https://hermes-labs-ai.github.io/eval-coverage-check-action/#counts=%7B%22pass%22%3A2%2C%22fail%22%3A3%2C%22no_scorer_result%22%3A1%7D). The link recreates the totals with synthetic data. Run the example below to see which cases failed and why.

Run [the membership desk example](inspect_orders.py) from the repository root with [uv](https://docs.astral.sh/uv/) and a new output directory. The first run downloads the pinned dependencies. Inspect uses a mock model, scripted replies and fictional service records. No account or live queue is involved.

```sh
uv run --no-project examples/inspect_orders.py orders
```

The script saves the six planned IDs before running Inspect. It reads the same native log twice. The first scorer checks the wording. The second checks the number and owner of new orders for each request.

| Member | Expected new orders | Service observation | Reply matches | Fulfilment |
| --- | ---: | --- | --- | --- |
| M01 | 1 | R51 for M01 | Yes | Pass |
| M02 | 1 | Complete log, no new order | Yes | Fail |
| M03 | 0 | R53 despite an open order | Yes | Fail |
| M04 | 0 | No order for an information request | Yes | Pass |
| M05 | 1 | Incomplete log | Yes | Unscored |
| M06 | 0 | R56 for M99 after a status question | Yes | Fail |

**Five cases scored, two passed.** Three failures still count towards coverage. For M05, an incomplete service log leaves the outcome unknown. The scorer returns no result. M02 shows why that distinction matters. Only a complete log supports a finding that no order was created.

To audit the file independently, run these commands with the Inspect extra installed. The first exits 0. The second exits 1 with one `no_scorer_result` even though the run itself succeeded.

```sh
eval-coverage-check inspect orders/orders.eval orders/planned.json match
eval-coverage-check inspect orders/orders.eval orders/planned.json fulfilment
```

For a real workflow, isolate each trial and tie every new order to the request that caused it. Count distinct order IDs across members after processing settles. Keep the original records private. These checks cannot establish whether a card was delivered.
