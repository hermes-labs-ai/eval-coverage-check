# How can 40 responses leave two pairs unscored?

[Replay both synthetic runs](#run-the-example). Each returned **40/40 responses**. The intact run scored **20/20 pairs**. The mixed run scored **18/20** because two of its three invalid responses belong to the same pair.

## Trace the three failures

To score a pair, both conditions (A and B) must return an object with just one field, `score`, an integer from 0 to 10.

| Mixed run | A | B |
| --- | --- | --- |
| [p2, epoch 3](mixed.jsonl#L15-L16) | Empty `{}` | Text `"7"` |
| [p4, epoch 1](mixed.jsonl#L31-L32) | Integer `4` | Boolean `true` |

**Which single response could you restore from the intact run to reach 19/20 pairs?**

<details>
<summary>Check your answer</summary>

**p4, epoch 1, B.** Its [original score was `5`](intact.jsonl#L32). A already has a valid score. Restoring either response for p2 alone leaves the other one invalid, so coverage stays at 18/20.

</details>

The replay checks whether each pair can be scored. It makes no judgment about which condition performed better.

## Run the example

Use Python 3.10 or later in a fresh virtual environment. Install [Eval Coverage Check 0.4.2](https://pypi.org/project/eval-coverage-check/0.4.2/) and run these commands from this directory.

```sh
python -m pip install --no-deps eval-coverage-check==0.4.2
python -B replay.py
python -B -m unittest -v
```

For offline installation, replace the first command with the one below, using the path to your local wheel.

```sh
python -m pip install --no-index --no-deps /path/to/eval_coverage_check-0.4.2-py3-none-any.whl
```

The replay reads only the bundled fixtures. It uses the installed CLI and requires no network, credentials or model calls.

## Expected output

```text
intact: 40/40 responses present
  Schema: 40 passed, 0 failed (CLI exit 0)
  Pairs: 20/20 scored, 0 unscored, 0 missing (CLI exit 0)
mixed: 40/40 responses present
  Schema: 37 passed, 3 failed (CLI exit 0)
  Pairs: 18/20 scored, 2 unscored, 0 missing (CLI exit 1)
```

Run `python -B replay.py --json` for the four aggregate receipts. The replay exits 0 when all four audits run successfully. The individual CLI exits describe coverage for each scorer.

The schema scorer returns a verdict for every response, including the three failures. Its coverage is complete, so the CLI exits 0. The paired scorer records two explicit unscored outcomes, so the CLI exits 1.

## Check the denominator

[The plan](plan.json) lists four case IDs across five epochs. Each ID and epoch defines one pair. The replay builds both the 20-pair plan and the 40-response plan before reading [intact](intact.jsonl) or [mixed](mixed.jsonl).

[The regression test](test_replay.py) removes both conditions for those same two pairs from the intact fixture. The remaining 36 responses all pass. The checker must still report **18/20 scored**, with two missing pair records and zero explicitly unscored pairs. If the replay shrinks the plan to the observed pairs, the test fails.
