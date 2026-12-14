# /// script
# requires-python = ">=3.10"
# dependencies = ["eval-coverage-check==0.3.0"]
# ///
"""Count explicit numeric answer scores in the seven controlled Waza pairs."""
import json
from pathlib import Path

from eval_coverage_check import audit


def coverage(pair):
    # The plan asks exactly one question per trial, fixed before parsing.
    plan = [{"id": "answer", "epoch": trial} for trial in (1, 2)]
    records = []
    for run in pair["input"]:
        value = run["validations"].get("answer", {}).get("score")
        # A missing numeric observation says nothing about a binary verdict.
        records.append({
            "id": "answer",
            "epoch": run["run_number"],
            "outcome": "scored" if type(value) in (int, float) else "no_scorer_result",
            "error": run["status"] == "error",
        })
    summary = audit({
        "schema_version": 1,
        "run": {"id": "pair", "attempt": "final", "scorer": "answer.score"},
        "planned": plan,
        "records": records,
    })["summary"]
    if summary["status"] == "held":
        raise ValueError("Ambiguous trial identities")
    with_error = summary["score_with_error_cases"]
    observed = summary["score_without_error_cases"] + with_error
    return observed, summary["planned_cases"], with_error


if __name__ == "__main__":
    pairs = json.loads(Path(__file__).with_name("result.json").read_bytes())["pairs"]
    print("Second trial    Waza mean   Numeric scores   Of which on error")
    for name, pair in pairs.items():
        count, total, errors = coverage(pair)
        print(f"{name:15} {pair['avg_score']:.2f}        {count}/{total}              {errors}")
