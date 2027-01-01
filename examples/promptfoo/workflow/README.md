# Did a support handoff fail, or was it never graded?

Run a support ticket through three checks. First catch an unlimited retry
before evaluation. Then inspect a handoff's grade and its quoted evidence.
Finally compare the grades with three cases planned before the run.

## Try it

Use a POSIX shell, `python3.12` with venv, Node 24.15+ in the 24.x line,
npm and curl. From the repository root, run the following. Setup downloads
two isolated Promptfoo runners and five pinned fixture files. Allow about
2 GB for the installations plus space for npm's cache.

```sh
work="$(mktemp -d)/handoff" &&
sh examples/promptfoo/workflow/setup.sh "$work" &&
"$work/venv/bin/python" examples/promptfoo/workflow/replay.py "$work"
```

The replay uses synthetic inputs, Echo and **scripted grader responses**.
It needs no key or model. Echo renders the triage prompt. The grading
stage uses fixed example replies, so this checks the workflow without
measuring a model's judgment or whether a model would obey the retry limit.

## Read the result

1. LintLang reports H2 for an unlimited retry. Only after restoring the
   three-attempt limit does Promptfoo render the ticket.
2. A ticket reference alone earns 5/10. Adding the owner and next step
   restores the approved reply and earns 9/10. Look for the cited words
   `Owner: Support` in the terminal.
3. Eval Coverage Check compares each fresh run with the same three IDs.

| Run | Passed | Failed | Missing | What changed |
| --- | ---: | ---: | ---: | --- |
| partial | 1 | 1 | 1 | The escalation lacks an owner and next step. No follow-up ran. |
| covered | 2 | 1 | 0 | The follow-up ran. The escalation still failed. |
| repaired | 3 | 0 | 0 | The escalation now includes the approved handoff. |

The first two evaluations exit 100 because a grade failed. The replay
checks those exits and the resulting counts. It also rejects an unknown
case ID. A successful replay exits zero. Run the last command again for a
fresh evidence directory. Under its `hermes-rubric/` folder, compare
`partial.json` with `partial-receipt.json`. Keep exports local because they
include text, citations and local file paths. The coverage receipt reports
aggregate counts and status.

## Reuse in CI

In a clean checkout with the prerequisites above, use the three setup
and replay commands as one shell step. They check the published 0.4.2
package. Run the repository tests separately to check your branch. To rerun in a trusted job with
the same setup, keep the work directory at its original absolute path and
repeat just the last command. Avoid uploading the working directory.
This smoke test fails on unexpected behavior, including a changed fixture
digest. For a release decision, separately require complete coverage and
your desired number of passing cases.

## How the examples connect

- [LintLang 1.0.1](https://github.com/hermes-labs-ai/lintlang/tree/119436197a1e12bf96712df40a1db1d34d33b29f/examples/promptfoo)
  checks the same chat JSON used by Promptfoo 0.128.0. Its exit gates the
  next stage. No rows from this rendering check enter the grade count.
- [Hermes Rubric 1.2.3](https://github.com/hermes-labs-ai/hermes-rubric/tree/ab6b945636951adac7defddb93cf1c3e0c380ad9/examples/promptfoo)
  supplies the Python assertion and replay backend. Promptfoo 0.127.0
  exports version 3 JSON. Each row carries the assessment under
  `gradingResult.componentResults[0].metadata.hermes_rubric`. The replay
  checks the target digest, quoted evidence and score before counting it.
- [Eval Coverage Check 0.4.2](../README.md) uses a separate mapping here
  because the original catalog example grades JSON structure.
  [The replay](replay.py) maps `vars.case_id` to the planned ID at epoch
  one and maps the verified boolean grade to pass or fail. Each export
  has one Echo provider, prompt, Python assertion and repetition. A plan
  entry outside the executed suite has no record. Unexpected or repeated
  IDs, swapped test inputs, wrong prompts and inconsistent grades stop the
  replay. Never combine attempts or join these exports by row position.
