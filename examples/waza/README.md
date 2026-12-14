# Was that zero measured?

In Waza v0.42.2, these three inputs all produce `"score": 0` after parsing and encoding the typed validation as JSON.

```json
{"passed": false, "score": 0}
{"passed": false}
{"passed": false, "score": null}
```

All three record a binary failure. Only the first supplies a number. Once the [typed result](https://github.com/microsoft/waza/blob/v0.42.2/internal/models/outcome.go#L386-L393) has replaced the original, the numeric field alone cannot tell you which input you had.

## What does a mean of 0.50 tell you?

We replayed the example in [Waza #1225](https://github.com/microsoft/waza/issues/1225) through the released parser and [statistics function](https://github.com/microsoft/waza/blob/v0.42.2/internal/orchestration/outcome.go#L10-L95). Each synthetic pair starts with a passing trial worth 1. The plan asks for one numeric `answer.score` in each trial.

| Second trial | Waza mean | Error runs | Numeric answers in the original pair |
| --- | ---: | ---: | ---: |
| Failed with an explicit zero | 0.50 | 0 | 2/2 |
| Failed with score omitted or null | 0.50 | 0 | 1/2 |
| Error with empty validations | 0.50 | 1 | 1/2 |
| Error with only a partial style grade | 0.50 | 1 | 1/2 |
| Error with a recorded answer score of 1 | 1.00 | 1 | 2/2 |
| Skipped with empty validations | 0.50 | 0 | 1/2 |

Every pair has operational pass rate 0.50 and `flaky: true`. The two error trials with a grade illustrate why the field matters. Waza [keeps partial grades unscored](https://github.com/microsoft/waza/blob/v0.42.2/internal/models/outcome.go#L290-L298). A score in regular validations can survive an operational error.

Waza’s typed writer emits a numeric score even for a zero-valued field. Preserving field presence at the first read only helps when the original input still distinguishes those cases. For newly generated reports, record grading completeness before saving. Keep partial results separate and leave completeness unknown when the expected graders or their completion cannot be established. A skipped trial stays in this fixed plan. These counts describe one field only. They cannot establish that every grader finished or determine how a gate should behave.

## Reproduce it

From the Eval Coverage Check repository root, use [uv](https://docs.astral.sh/uv/) to audit the [captured inputs](result.json) with the published checker. No Waza installation or model access is needed.

```sh
uv run --no-project examples/waza/check.py
```

To regenerate the measurements, inspect [the Go probe](probe.go) and run the following with Bash, Git and Go (tested with 1.26.4). The first run downloads Waza and Go dependencies. The script checks the release commit in a temporary checkout, enables Waza’s offline guard and compares the result byte for byte.

```sh
bash examples/waza/replay.sh
```

The seven 1.9 inputs are controlled parser cases. The probe also reads Waza’s 1.0 and 1.4 compatibility fixtures. Both original scores round-trip as 1. Substituting zero, omitting the score or setting it to null **in memory** produces zero in each case. These edits isolate one field. They say nothing about how often incomplete records occur. No evaluation was run, and the example does not import arbitrary Waza reports.
