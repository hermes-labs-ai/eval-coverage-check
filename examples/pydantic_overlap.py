# /// script
# requires-python = ">=3.12"
# dependencies = ["eval-coverage-check==0.3.0", "pydantic-evals==2.81.0"]
# ///
"""Compare score coverage on two single-attempt Pydantic Evals reports."""

import json
import math
from statistics import mean

from pydantic_evals import Case, Dataset
from pydantic_evals.evaluators import Evaluator

from eval_coverage_check import audit


def _usable(report, plan, score):
    if report.failures or report.report_evaluator_failures:
        raise ValueError("Resolve task or report-level failures before comparing")
    records, values = [], {}
    for case in report.cases:
        if case.source_case_name is not None:
            raise ValueError("Repeated cases need an explicit reduction policy")
        result = case.scores.get(score)
        if result is not None:
            value = result.value
            if type(value) not in (int, float) or not math.isfinite(value):
                raise ValueError("Expected a finite numeric score")
            values[case.name] = value
        records.append({
            "id": case.name,
            "epoch": 1,
            "outcome": "scored" if result is not None else "no_scorer_result",
            "error": bool(case.evaluator_failures),
        })

    checked = audit({
        "schema_version": 1,
        "run": {"id": "pydantic-evals", "attempt": "1", "scorer": score},
        "planned": plan,
        "records": records,
    })
    if checked["summary"]["status"] == "held":
        raise ValueError("Duplicate or unplanned case names")
    return {
        row["id"]: values[row["id"]]
        for row in checked["details"] if row["state"] == "scored"
    }


def paired_coverage(before, after, planned_names, score):
    """Supply unique names from the original plan, independent of either report."""
    if not isinstance(planned_names, (list, tuple)) or not all(
        isinstance(name, str) for name in planned_names
    ):
        raise ValueError("Expected a list or tuple of planned case names")
    plan = [{"id": name, "epoch": 1} for name in planned_names]
    left, right = (_usable(report, plan, score) for report in (before, after))
    paired = left.keys() & right.keys()
    return {
        "planned": len(plan),
        "before_scored": len(left),
        "after_scored": len(right),
        "paired": len(paired),
        "before_only": len(left) - len(paired),
        "after_only": len(right) - len(paired),
        "neither": len(plan) - len(left.keys() | right.keys()),
        "paired_changed": sum(left[k] != right[k] for k in paired) if paired else None,
        "paired_before_mean": mean(left[k] for k in paired) if paired else None,
        "paired_after_mean": mean(right[k] for k in paired) if paired else None,
    }


def demo():
    names = ("a", "b", "c", "d")

    def run(timeout):
        class LocalJudge(Evaluator):
            def evaluate(self, ctx):
                if ctx.inputs == timeout:
                    raise TimeoutError("Synthetic judge timeout")
                return {"judge": float(ctx.inputs in ("c", "d"))}

        dataset = Dataset(
            name="overlap",
            cases=[Case(name=name, inputs=name) for name in names],
            evaluators=[LocalJudge()],
        )
        return dataset.evaluate_sync(lambda x: x, progress=False)

    before, after = run("d"), run("a")
    return {
        "before_mean": before.averages().scores["judge"],
        "after_mean": after.averages().scores["judge"],
        **paired_coverage(before, after, names, "judge"),
    }


if __name__ == "__main__":
    print(json.dumps(demo(), indent=2, allow_nan=False))
