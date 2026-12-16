# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = ["eval-coverage-check==0.4.1", "inspect-ai==0.3.297", "pydantic-evals==2.81.0"]
# ///
"""Two synthetic comparisons with equal reported gains and opposite paired changes."""

import json
from itertools import product
from tempfile import TemporaryDirectory

from eval_coverage_check import audit
from eval_coverage_check.core import compare

PLAN = "ABCDEF"
# A binary grade per planned case. A dash forces an error before a grade exists.
CONTROLS = {"loss": ("1000--", "00--11"), "gain": ("0010--", "10--10")}


def pydantic_report(row):
    from pydantic_evals import Case, Dataset
    from pydantic_evals.evaluators import Evaluator

    class Grade(Evaluator):
        def evaluate(self, ctx):
            grade = row[PLAN.index(ctx.inputs)]
            if grade == "-":
                raise TimeoutError("Synthetic evaluator timeout")
            return {"grade": float(grade)}

    dataset = Dataset(
        name="control",
        cases=[Case(name=k, inputs=k) for k in PLAN],
        evaluators=[Grade()],
    )
    report = dataset.evaluate_sync(lambda x: x, progress=False)
    return report.averages().scores["grade"], [
        (c.name, c.scores.get("grade"), bool(c.evaluator_failures))
        for c in report.cases
    ]


def inspect_report(row):
    from inspect_ai import Task, eval
    from inspect_ai.dataset import Sample
    from inspect_ai.scorer import Score, mean, scorer
    from inspect_ai.solver import solver

    @solver
    def replay():
        async def solve(state, generate):
            if row[PLAN.index(state.input)] == "-":
                raise TimeoutError("Synthetic solver timeout")
            return state

        return solve

    @scorer(metrics=[mean()])
    def grade():
        async def score(state, target):
            return Score(value=int(row[PLAN.index(state.input)]))

        return score

    with TemporaryDirectory() as folder:
        task = Task(
            dataset=[Sample(id=k, input=k) for k in PLAN],
            solver=replay(),
            scorer=grade(),
        )
        log = eval(
            task,
            model="mockllm/model",
            display="none",
            fail_on_error=False,
            score_on_error=False,
            log_dir=folder,
        )[0]
        if log.status != "success":
            raise RuntimeError("Synthetic Inspect run did not finish")
        return log.results.scores[0].metrics["mean"].value, [
            (s.id, (s.scores or {}).get("grade"), bool(s.error)) for s in log.samples
        ]


def read_report(run, row):
    average, results = run(row)
    records = []
    for key, score, error in results:
        if score is None:
            outcome = "no_scorer_result"
        elif score.value in (0, 1):
            outcome = "pass" if score.value else "fail"
        else:
            raise ValueError("Expected a binary grade")
        records.append({"id": key, "epoch": 1, "outcome": outcome, "error": error})
    report = audit(
        {
            "schema_version": 1,
            "run": {"id": row, "attempt": "1", "scorer": "grade"},
            "planned": [{"id": k, "epoch": 1} for k in PLAN],
            "records": records,
        }
    )
    symbols = {"pass": "1", "fail": "0", "error_without_score": "-"}
    actual = "".join(symbols.get(c["state"], "?") for c in report["details"])
    if report["summary"]["status"] == "held" or actual != row:
        raise ValueError(f"Unexpected case states for {row}: {actual}")
    return average, report


def replay_controls(run):
    results = {}
    for label, (before, after) in CONTROLS.items():
        first, left = read_report(run, before)
        second, right = read_report(run, after)
        pair = compare(left, right)["summary"]
        paired = sum(pair[k] for k in ("cc", "ci", "ic", "ii"))
        results[label] = {
            "reported_means": [first, second],
            "scored": [
                s["score_without_error_cases"]
                for s in (left["summary"], right["summary"])
            ],
            "paired": paired,
            "paired_change": (pair["ic"] - pair["ci"]) / paired,
            "withheld": pair["withheld"],
        }
    return results


def possible_directions(before, after):
    """Count possible full-plan directions without assigning probabilities."""
    outcomes = {"worse": 0, "tied": 0, "better": 0}
    a, b = before.count("-"), after.count("-")
    for fills in product((0, 1), repeat=a + b):
        delta = after.count("1") + sum(fills[a:]) - before.count("1") - sum(fills[:a])
        outcomes["worse" if delta < 0 else "better" if delta > 0 else "tied"] += 1
    return outcomes


if __name__ == "__main__":
    for run in (pydantic_report, inspect_report):
        print(run.__name__, json.dumps(replay_controls(run), indent=2))
    for label, rows in CONTROLS.items():
        print(label, "full-plan completions", possible_directions(*rows))
