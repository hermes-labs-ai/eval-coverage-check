# The retry passed. What happened to the other three tickets?

A routing team tests four tickets. One times out before it gets a route.
The team retries just that ticket and sees **1/1 passed**. Can they close the review?

| Ticket | First attempt | Separate retry | Next action |
| --- | --- | --- | --- |
| Refund | Correct queue | — | Keep the pass |
| Address | Sent to refunds | — | Fix the routing rule |
| Invoice | Evaluator timed out | — | Score the saved answer |
| Return | No task row | Correct queue | Record the recovery separately |

**Keep the review open.** Only two of four tickets had scores on the first attempt.
One passed. The retry tells us the return ticket worked on a second try.
The address error stands and the invoice still has no verdict.

## Run it locally

From the repository root with [uv](https://docs.astral.sh/uv/), run

```sh
uv run --no-project examples/phoenix_retry/replay.py
```

The first run downloads Python dependencies. The exercise itself needs no server,
model or API key. It compares both normalized inputs with [attempts.json](attempts.json)
before printing the counts.

```text
initial: 2/4 scored, 1 pass, 1 fail, 1 error without score, 1 missing record
retry: 1/1 scored, 1 pass, 0 fail, 0 error without score, 0 missing record
```

## What the client returned

[replay.py](replay.py) runs the real [Phoenix Python client 5.0.0](https://pypi.org/project/arize-phoenix-client/5.0.0/)
twice against synthetic tickets. An in-memory HTTP transport answers the client's
dataset reads. The script sets the dry-run sample size to each planned roster's
length and disables automatic retries.

In this dry run, the synthetic task timeout left no row in `task_runs`.
A missing row alone cannot explain why a task is absent. We know the cause
here because we injected it. The invoice task returned an answer, and its
evaluation returned an error without a result. Counting only returned tasks
would lose one ticket. Counting only numeric scores would lose two.

For each attempt, join `evaluation_runs[].experiment_run_id` to `task_runs[].id`,
then match `dataset_example_id` to the roster fixed before execution. Keep
attempts separate even when their temporary IDs coincide. The fixture retains
only checker inputs, omitting task content, error text, trace IDs and timestamps.

This example covers one repetition and one binary evaluator. It does not test
a hosted Phoenix server, resume behavior or a production export. In a real
review, retain the original answer privately if you need to retry just the
evaluator. A fresh full run can establish a new four-ticket result.
