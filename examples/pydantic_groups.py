# /// script
# requires-python = ">=3.12"
# dependencies = ["eval-coverage-check==0.3.0", "pydantic-evals==2.81.0"]
# ///
"""Compare named assertions, require a check, or group results by language."""

import argparse
import json
from collections import Counter, defaultdict
from statistics import mean

from pydantic_evals import Case, Dataset
from pydantic_evals.evaluators import Evaluator

from eval_coverage_check import audit


def _summary(states, minimum=None):
    n = sum(states.values())
    passed = states["pass"]
    observed = passed + states["fail"]
    counts = {
        "planned": n,
        "passed": passed,
        "failed_assertion": states["fail"],
        "task_errors": states["task_error"],
        "evaluator_errors": states["error_with_score"] + states["error_without_score"],
        "absent_assertion": states["no_scorer_result"],
        "missing_case": states["missing_record"],
        "observed_pass_rate": passed / observed if observed else None,
        "confirmed_per_planned": passed / n,
    }
    if minimum is not None:
        counts["below_minimum"] = n < minimum
    return counts


def _states(report, plan, assertion, *, languages=None):
    if report.report_evaluator_failures:
        raise ValueError("Resolve report evaluator failures first")
    if not isinstance(plan, (list, tuple)) or not all(
        isinstance(name, str) and name.strip() for name in plan
    ):
        raise ValueError("Supply the original list of case names")
    if not isinstance(assertion, str) or not assertion.strip():
        raise ValueError("Supply one assertion name")
    records, crashed = [], set()
    for rows, task_error in ((report.cases, False), (report.failures, True)):
        for case in rows:
            if case.source_case_name is not None:
                raise ValueError("Repeated cases need a reduction policy")
            if languages is not None and (
                case.name not in languages or not isinstance(case.metadata, dict)
                or case.metadata.get("language") != languages[case.name]
            ):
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
        "planned": [{"id": name, "epoch": 1} for name in plan],
        "records": records,
    })
    if checked["summary"]["status"] == "held":
        raise ValueError("Duplicate or unexpected records")
    return {
        row["id"]: "task_error" if row["id"] in crashed else row["state"]
        for row in checked["details"]
    }


def required_assertion(report, plan, assertion):
    """Require an explicit, error-free True for each planned name in one run."""
    states = Counter(_states(report, plan, assertion).values())
    counts = _summary(states)
    return {**counts, "met": counts["passed"] == counts["planned"]}


def compare_assertion(before, after, plan, assertion):
    """Match one fixed Boolean check by case name. None means insufficient evidence."""
    left = _states(before, plan, assertion)
    right = _states(after, plan, assertion)
    return [
        {
            "case": name, "assertion": assertion,
            "before": left[name], "after": right[name],
            "changed": left[name] != right[name]
            if {left[name], right[name]} <= {"pass", "fail"} else None,
        }
        for name in plan
    ]


def comparison_demo():
    """Two cases, two fixed predicates and a change in evaluator order."""
    class HasPrice(Evaluator):
        def evaluate(self, ctx):
            return "USD 10" in ctx.output

    class HasDate(Evaluator):
        def evaluate(self, ctx):
            return "2027-01-15" in ctx.output

    plan = ["quote", "dispatch"]
    answers = {"quote": "USD 10", "dispatch": "2027-01-15"}

    def run(outputs, checks):
        dataset = Dataset(
            name="orders",
            cases=[Case(name=name, inputs=name) for name in plan],
            evaluators=checks,
        )

        def answer(name):
            return outputs[name]

        return dataset.evaluate_sync(answer, progress=False)

    base = run(answers, [HasPrice(), HasDate()])
    swapped = {"quote": answers["dispatch"], "dispatch": answers["quote"]}
    for label, outputs in (("Order only", answers), ("Order and answers", swapped)):
        current = run(outputs, [HasDate(), HasPrice()])
        print(label)
        print(current.render(baseline=base, width=90, include_durations=False))
        rows = [
            row for check in ("HasPrice", "HasDate")
            for row in compare_assertion(base, current, plan, check)
        ]
        changed = sum(row["changed"] is True for row in rows)
        unknown = sum(row["changed"] is None for row in rows)
        print(f"By name: {changed} changed, {unknown} unresolved")
        for row in rows:
            print(f"  {row['case']:9} {row['assertion']:9} {row['before']} -> {row['after']}")
        print()


def by_language(report, roster, assertion, *, minimum=3):
    """roster is a sequence of (unique case name, language) pairs saved before the run."""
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
        plan.append(name)
        languages[name] = language

    groups = defaultdict(Counter)
    total = Counter()
    for name, state in _states(report, plan, assertion, languages=languages).items():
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


SCENARIOS = ("pass", "fail", "omit", "omit-all")


def required_demo(scenario):
    """Keep four quality assertions per case and vary the essential check."""
    if scenario not in SCENARIOS:
        raise ValueError("Unknown scenario")
    plan = [f"item-{i}" for i in range(20)]

    class Checks(Evaluator):
        def evaluate(self, ctx):
            values = {f"quality_{i}": True for i in range(4)}
            if scenario == "omit-all" or (scenario == "omit" and ctx.inputs < 4):
                return values
            values["essential"] = not (scenario == "fail" and ctx.inputs < 4)
            return values

    dataset = Dataset(
        name="required",
        cases=[Case(name=name, inputs=i) for i, name in enumerate(plan)],
        evaluators=[Checks()],
    )
    report = dataset.evaluate_sync(str, progress=False)
    observed = [a.value for case in report.cases for a in case.assertions.values()]
    return {
        "all_assertions": {"passed": sum(observed), "observed": len(observed)},
        "essential": required_assertion(report, plan, "essential"),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--required", choices=SCENARIOS,
                      help="Run the required assertion example. Exit 1 if unmet.")
    mode.add_argument("--compare", action="store_true",
                      help="Show how reordering checks can hide changed answers.")
    args = parser.parse_args()
    if args.compare:
        comparison_demo()
        raise SystemExit(0)
    scenario = args.required
    result = required_demo(scenario) if scenario else demo()
    print(json.dumps(result, indent=2, allow_nan=False))
    if scenario and not result["essential"]["met"]:
        raise SystemExit(1)
