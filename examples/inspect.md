# Find a regression behind unchanged accuracy

Both Inspect runs get one of two cases right. Compare the cases and you’ll find that **both answers changed**. On the same logs a second scorer, Hermes Rubric, returns only one numeric score per run. The two scorers need separate coverage checks.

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

## Inspect individual cases in the browser

```sh
inspect log dump demo/before.eval > demo/before.json
inspect log dump demo/after.eval > demo/after.json
```

Open [Compare two runs](https://hermes-labs.ai/research/examples/eval-coverage-check/index.html#compare), select both full JSON exports and `demo/planned.json`, then enter `match`. Expand **Show planned case states locally**. Keep real logs and exports private because they can include prompts, model responses and scorer metadata.
