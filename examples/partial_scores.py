# /// script
# requires-python = ">=3.10"
# dependencies = ["eval-coverage-check==0.3.0"]
# ///
"""Can three unresolved grades change which run wins? Synthetic binary trials."""

from eval_coverage_check import audit


def fixture():
    """The first three trials exhausted their retries. The fourth failed grading criteria."""
    plan = [{"id": i, "epoch": 1} for i in range(20)]
    records = [
        {
            **case,
            "outcome": "no_scorer_result" if i < 3 else "fail" if i == 3 else "pass",
            "error": i < 3,
        }
        for i, case in enumerate(plan)
    ]
    return {
        "schema_version": 1,
        "run": {"id": "candidate", "attempt": "final", "scorer": "binary"},
        "planned": plan,
        "records": records,
    }


def comparison(candidate, baseline_passes):
    """Assume a fully graded baseline on the identical plan with equal weights."""
    receipt = audit(candidate)["summary"]
    if receipt["status"] == "held":
        raise ValueError("Resolve the held receipt before comparing runs.")
    counts = receipt["states"]
    if counts["scored"]:
        raise ValueError("Supply explicit pass/fail labels for every usable score.")
    total = receipt["planned_cases"]
    if type(baseline_passes) is not int or not 0 <= baseline_passes <= total:
        raise ValueError("Expected a baseline pass count within the plan.")
    passed = counts["pass"]
    graded = passed + counts["fail"]
    unresolved = total - graded
    # Keep counts integral. Rounding the two displayed percentages can hide a tie.
    needed = baseline_passes - passed
    return {
        "graded": graded,
        "passes": passed,
        "unresolved": unresolved,
        "planned": total,
        "possible_passes": (passed, passed + unresolved),
        "results": [
            "loss" if extra < needed else "tie" if extra == needed else "win"
            for extra in range(unresolved + 1)
        ],
    }


if __name__ == "__main__":
    baseline = 18
    result = comparison(fixture(), baseline)
    low, high = result["possible_passes"]
    n = result["planned"]
    print(f"Graded trials: {result['passes']}/{result['graded']} vs {baseline}/{n}")
    print(f"Full plan: {low}/{n} to {high}/{n} vs {baseline}/{n}")
    for extra, decision in enumerate(result["results"]):
        print(f"{extra} of {result['unresolved']} unresolved trials pass -> {decision}")
