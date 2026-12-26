# Same score, different answers

A class exercise of about ten minutes on comparing two evaluation runs. Students see two equal scores and predict what changed. Then they check the runs case by case and find a case that neither run recorded.

You need a browser and a projector. There is no account, API key, install or model call. The data is made up for teaching. The timings are estimates, since we haven't run this with a class yet. Allow twelve minutes for a large one.

**Students will be able to**

- explain why equal accuracy doesn't mean equal answers
- say what they would need to notice a case that left no result

For optional partner work, [trade a comparison](#can-a-classmate-reconstruct-both-scores) or [replay a missing score](#try-the-same-gap-in-github-actions) in a browser.

## Before class

1. Open the [comparison page](https://hermes-labs.ai/research/examples/eval-coverage-check/index.html#compare) and click **Try two runs with matching totals**. Check that the heading says **4 of 6 cases comparable.**
2. Open **Show planned case states locally** and zoom in until the table is readable from the back of the room. 150–200% works on a 1280×720 display. At 250% the last column is cut off.
3. Reload to hide the result, then scroll up to the button. The case names give away the answers, so keep the page off the projector until students have made their predictions.
4. Copy the slide below.

## Slide

> Imagine we gave an AI model the same questions before and after an update. We call each question a case. This table covers four cases. A scorer marked each one C (correct) or I (incorrect) in each run, and its two marks may differ. The table shows totals only. (These results are made up.)
>
> | Run | C | I | Accuracy |
> | --- | ---: | ---: | ---: |
> | Before | 2 | 2 | 50% |
> | After | 2 | 2 | 50% |
>
> **How many of these four cases could have a different mark after the update? List every possible number.**

## Run it

| Minutes | Do this | Listen for |
| --- | --- | --- |
| 0–3 | Show the slide. Give pairs a minute, then take answers. | **0, 2 or 4.** To keep two correct, every C → I needs a matching I → C. |
| 3–6 | Click **Try two runs with matching totals**. Open **Show planned case states locally** and go straight to **Show cases → Regressed**, then **Improved**. Scroll so the case is in view. Explain that “Reported pass” means C, “Reported fail” means I, and the Type and Epoch columns don't matter here. | Two of the four marks changed. `c-to-i` got worse and `i-to-c` got better, so the score stayed at 50%. |
| 6–7 | Scroll up to the heading, **4 of 6 cases comparable.** Ask, “What happened to the other two?” Scroll back down, choose **Withheld** and say, “This one scored 0.5 both times. The page calls that ‘Other recorded score.’” | `numeric` has a score in both runs, but 0.5 is neither C nor I. The page leaves it out of the comparison. |
| 7–10 | Choose **Missing record**. Say, “A log is the file a run saves. Neither log mentions this case. How does the page know about it?” Then ask, “What if we had built the list of cases from the results in the two logs?” | The page also reads a **roster**, a list of the six planned cases. A roster built from these results would have five cases and report none missing. |

**Exit ticket or homework.** Write two sentences about these two runs that you could defend.

**Model answer.** “Four of the six planned cases were marked C or I in both runs, and each run had two marked correct, but one case went from correct to incorrect and one from incorrect to correct. Of the other two, one scored 0.5 both times and one left no record.”

Push back on “the update changed nothing” and “the update made the model worse.” Two marks did change. But in this example each case ran once per version, a model can answer the same question differently each time, and a scorer can make mistakes. These results can't show that the update caused either change.

## Expected results

| Case | Before | After | Outcome on the page |
| --- | --- | --- | --- |
| `kept-c` | C | C | Both correct |
| `c-to-i` | C | I | Regressed |
| `i-to-c` | I | C | Improved |
| `kept-i` | I | I | Both incorrect |
| `numeric` | 0.5 | 0.5 | Withheld |
| `missing` | No record | No record | Missing record |

The page shows 0.5 as “Other recorded score.” If the page won't load, put this table on the board at minute three.

## Can a classmate reconstruct both scores?

[Open the six-case replay](https://hermes-labs-ai.github.io/eval-coverage-check/#pair=%7B%22cc%22%3A1%2C%22ci%22%3A1%2C%22ic%22%3A1%2C%22ii%22%3A1%2C%22missing%22%3A1%2C%22withheld%22%3A1%7D) and select **Run synthetic comparison**. The four comparable cases give two correct answers before and two after.

1. Move one case from **Both incorrect** to **Incorrect to correct**. Set those counts to 0 and 2 respectively. Keep the other four counts unchanged.
2. Predict the new accuracies among comparable cases. Run the comparison again and select **Download review note**.
3. Give a partner just the edited link from your note. Ask them to calculate both accuracies and explain one thing the link leaves out. They can change a different pair of counts and return a new puzzle.

<details>
<summary>Check the answer</summary>

Before, the one case correct both times and the one regression give 2/4. After, the case correct both times and the two improvements give 3/4. There are still six planned cases. The missing and withheld cases supply no comparable labels. The link carries counts and status. It cannot tell your partner which questions changed or why.

</details>

## Why the roster has to come first

A useful roster is **independent** and **frozen**. Write it from the evaluation plan, not from the results. Fix it before the first run and keep a dated copy, such as a Git commit.

A roster built from the results can only contain cases that left a result. To see this, [clone the repository](https://github.com/hermes-labs-ai/eval-coverage-check) and run this script from its top folder. It needs Node 22 or newer.

```sh
node examples/classroom/roster.mjs
```

```text
Roster written before the runs: 6 planned, 1 missing, 1 withheld, 4 compared
Roster built from the results:  5 planned, 0 missing, 1 withheld, 4 compared
```

The runs and scores are identical. Only the list of cases changed. A roster still can't tell you why a case is missing or whether the plan covered the right cases.

## If students ask

**The 0.5 scores match. Why not compare them?** The page compares C and I marks only. Turning 0.5 into either one would need a threshold that nobody gave it.

**Don't real logs list the planned cases?** Some do. Inspect AI logs list the sample IDs selected for the run, including any that never produced a record. Cases cut by `--limit` or `--sample-id` aren't on that list. The example logs leave the list out.

**Would a significance test catch the two changed marks?** McNemar's test wouldn't. It asks whether the two accuracies differ, and here the two changes cancel exactly.

**Why does this matter for dangerous capability evaluations?** A score covers only the cases that were scored. A hard task that crashed with a recorded error is a real failed attempt, but it has no score to count. A planned task with no record shows only that the log doesn't cover the plan. It doesn't say why. The optional example below shows the difference.

## Optional: a wrong answer, a crash and a gap

This extra takes about five minutes and isn't part of the ten-minute exercise. Use it to prepare, or in a lecture on dangerous capability evaluations. None of the three planned cases has a passing score, but each one supports a different conclusion.

[`run.json`](run.json) is a made-up log, cut down to the fields the checker reads, in the shape Inspect AI 0.3.297 writes. [`planned.json`](planned.json) is the roster, fixed before the run. From the repository's top folder, run:

```sh
node examples/classroom/evidence.mjs
```

```text
wrong-answer  fail                 score: I
crashed       error_without_score  error: RuntimeError('Synthetic crash before scoring')
not-in-log    missing_record       no record in this log
Coverage incomplete: 3 planned, 2 with a record, 1 with a score and no error
The run itself reports success, with 1 of 2 samples completed
```

To use the browser instead, download both files and open the [comparison page](https://hermes-labs.ai/research/examples/eval-coverage-check/index.html). Under **Use your own evidence**, choose `run.json` as the dump and `planned.json` as the roster. Enter `answer` as the scorer key and click **Check coverage**. The table shows one case each as Reported fail, Error without score and Missing record. Open **Show planned case states locally** to see which case is which.

| Case | What the log shows | What it can't show |
| --- | --- | --- |
| `wrong-answer` | The case finished, and the scorer marked the answer incorrect. | Whether the scorer was right. |
| `crashed` | The attempt ended with an error and no score, and the log keeps the error. This is a real failure of the model, its tools or the harness. The message may say which. | What the answer would have scored. |
| `not-in-log` | No record of this case. Only the roster shows that it was planned. | Whether it ran, crashed or was skipped. |

The run still reports success, with one of two samples completed. Inspect does that when a run is set to tolerate errors. A score from this run would count only `wrong-answer`.

## Try the same gap in GitHub Actions

Could a classmate reproduce the coverage result without seeing the log? The [classroom workflow](../../.github/workflows/classroom.yml) checks the report below against the files in this exercise. A second runner gets just the counts. It builds new cases and checks that the same gap appears.

Follow **Replay these counts in your browser** below. Predict what will happen to coverage, then choose **Score all three as wrong**. All three cases now have scores, even though none passed. Expand **Get a browser link or GitHub workflow** to give a partner the changed example. No repository or account is needed.

For a CI exercise, expand **Reproduce these counts in another repository** instead. Try `{"fail": 3}` on the second run.

### Evaluation coverage · incomplete

**1 of 3 planned cases scored without error**

fail **1** · error without score **1** · missing record **1**

Compare the frozen plan with the export before changing the scorer.

[Replay these counts in your browser](https://hermes-labs-ai.github.io/eval-coverage-check-action/#counts=%7B%22fail%22%3A1%2C%22error_without_score%22%3A1%2C%22missing_record%22%3A1%7D) · The link contains the counts above. Review them before sharing.

<details>
<summary>Reproduce these counts in another repository</summary>

Save as `.github/workflows/coverage-demo.yml` on the default branch and choose **Run workflow**.
Expect it to **fail the coverage check**. The example creates synthetic records from these counts.
It cannot recover the original cases or explain their cause.

```yaml
name: Replay evaluation coverage
on: workflow_dispatch
permissions: {}
jobs:
  replay:
    runs-on: ubuntu-latest
    steps:
      - uses: hermes-labs-ai/eval-coverage-check-action/replay@c9e87afa4972c92a11d33785256651be4cdbdfcc
        with:
          counts: '{"fail": 1, "error_without_score": 1, "missing_record": 1}'
```

Compare `{"pass": 3}` with `{"pass": 2, "missing_record": 1}` to see one missing case change the result.

For real data, grant `contents: read`, add a checkout step and replace the replay step with this one.
Use your own paths and scorer key.

```yaml
- uses: hermes-labs-ai/eval-coverage-check-action@c9e87afa4972c92a11d33785256651be4cdbdfcc
  with:
    log: evals/run.json
    roster: evals/planned.json
    scorer: match
```

</details>

[Check your own Inspect export with Eval Coverage Check](https://github.com/hermes-labs-ai/eval-coverage-check-action/tree/c9e87afa4972c92a11d33785256651be4cdbdfcc#eval-coverage-check-action) · [Try the local browser checker](https://hermes-labs.ai/research/examples/eval-coverage-check/index.html#your-run)

## Go further

Section 2 of the [Precise Records notebook](https://github.com/hermes-labs-ai/research-playground/blob/main/notebooks/telemetry.ipynb), “Reconcile the export with the plan,” asks what pass rates are possible when one planned result is missing. It uses the Python standard library and runs offline in Jupyter. It accompanies [*Precise Records, Unstable Meanings*](https://hermes-labs.ai/research/precise-records-unstable-meanings) (Bosch, 2026), a preprint that has not been peer reviewed. The paper audits what one agent deployment's logs could and couldn't support.

**One group collected 40 responses and another collected 36. How could both have scores for 18 of 20 pairs?** Each pair needs two valid responses. Ask students to sketch or describe the two remaining pairs for each group. Label each response valid, invalid or missing. Compare their answers with the [40-response example](../paired-coverage/README.md#trace-the-three-failures) and the [36-response test](../paired-coverage/README.md#check-the-denominator).

## Who made this

Hermes Labs wrote this exercise, the checker, the notebook and the paper. The comparison page also links to our paid evaluation service. The exercise doesn't use it. You can adapt and share this guide and the checker under the [MIT license](https://github.com/hermes-labs-ai/eval-coverage-check/blob/main/LICENSE). The notebook and paper are under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
