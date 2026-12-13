# /// script
# requires-python = ">=3.12"
# dependencies = ["eval-coverage-check==0.3.0", "pydantic-evals==2.81.0"]
# ///
"""Count confirmed assertion passes against an independent language roster."""

import json
from collections import Counter, defaultdict
from statistics import mean

from pydantic_evals import Case, Dataset
from pydantic_evals.evaluators import Evaluator

from eval_coverage_check import audit


def _summary(states, minimum):
    n = sum(states.values())
    passed = states["pass"]
    observed = passed + states["fail"]
    return {
        "planned": n,
        "passed": passed,
        "failed_assertion": states["fail"],
        "task_errors": states["task_error"],
        "evaluator_errors": states["error_with_score"] + states["error_without_score"],
        "absent_assertion": states["no_scorer_result"],
        "missing_case": states["missing_record"],
        "observed_pass_rate": passed / observed if observed else None,
        "confirmed_per_planned": passed / n,
        "below_minimum": n < minimum,
    }


def by_language(report, roster, assertion, *, minimum=3):
    """roster is a sequence of (unique case name, language) pairs saved before the run."""
    if report.report_evaluator_failures:
        raise ValueError("Resolve report evaluator failures first")
    if type(minimum) is not int or minimum < 1:
        raise ValueError("Use a positive minimum planned count")
    if not isinstance(roster, (list, tuple)):
        raise ValueError("Supply the original roster")
    plan, languages = [], {}
    for pair in roster:
        if not isinstance(pair, (list, tuple)) or len(pair) != 2:
            raise ValueError("Expected case name and language")
        name, language = pair
        if not all(isinstance(x, str) and x.strip() for x in pair):
            raise ValueError("Use nonempty case names and language labels")
        plan.append({"id": name, "epoch": 1})
        languages[name] = language

    records, crashed = [], set()
    for rows, task_error in ((report.cases, False), (report.failures, True)):
        for case in rows:
            if case.source_case_name is not None:
                raise ValueError("Repeated cases need a reduction policy")
            if (case.name not in languages or not isinstance(case.metadata, dict)
                    or case.metadata.get("language") != languages[case.name]):
                raise ValueError("Unexpected case or language mismatch")
            outcome = "no_scorer_result"
            if task_error:
                crashed.add(case.name)
            elif assertion in case.assertions:
                value = case.assertions[assertion].value
                if type(value) is not bool:
                    raise ValueError("Expected a boolean assertion")
                outcome = "pass" if value else "fail"
            records.append({
                "id": case.name, "epoch": 1, "outcome": outcome,
                "error": task_error or bool(case.evaluator_failures),
            })

    checked = audit({
        "schema_version": 1,
        "run": {"id": "pydantic-evals", "attempt": "1", "scorer": assertion},
        "planned": plan,
        "records": records,
    })
    if checked["summary"]["status"] == "held":
        raise ValueError("Duplicate or unexpected records")
    groups = defaultdict(Counter)
    total = Counter()
    for row in checked["details"]:
        name = row["id"]
        state = "task_error" if name in crashed else row["state"]
        groups[languages[name]][state] += 1
        total[state] += 1

    results = {key: _summary(counts, minimum) for key, counts in groups.items()}
    rates = [row["confirmed_per_planned"] for row in results.values()]
    compare = len(rates) > 1 and not any(row["below_minimum"] for row in results.values())
    return {
        "languages": results,
        "pooled": _summary(total, minimum),
        "equal_language_confirmed_rate": mean(rates),
        "confirmed_rate_gap": max(rates) - min(rates) if compare else None,
    }


def demo():
    roster = [(f"en{i}", "en") for i in range(4)] + [(f"es{i}", "es") for i in range(3)]

    class Match(Evaluator):
        def evaluate(self, ctx):
            return {"match": ctx.output == ctx.inputs}

    def echo(name):
        if name in {"es1", "es2"}:
            raise TimeoutError("Synthetic task timeout")
        return name

    dataset = Dataset(
        name="languages",
        cases=[Case(name=n, inputs=n, metadata={"language": lang}) for n, lang in roster],
        evaluators=[Match()],
    )
    return by_language(dataset.evaluate_sync(echo, progress=False), roster, "match")


if __name__ == "__main__":
    print(json.dumps(demo(), indent=2, allow_nan=False))
