"""Audit two synthetic response sets with Eval Coverage Check 0.4.2."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from eval_coverage_check import __version__

HERE = Path(__file__).resolve().parent
FIXTURES = ("intact", "mixed")


def freeze_plan():
    """Derive both rosters before opening either response file."""
    pairs = json.loads((HERE / "plan.json").read_text(encoding="utf-8"))
    calls = [
        {"id": f"{pair['id']}/{condition}", "epoch": pair["epoch"]}
        for pair in pairs
        for condition in "AB"
    ]
    return calls, pairs


def read_responses(name):
    with (HERE / f"{name}.jsonl").open(encoding="utf-8") as source:
        return [json.loads(line) for line in source]


def valid_output(output):
    """The synthetic schema requires exactly one integer score from 0 to 10."""
    return (
        isinstance(output, dict)
        and output.keys() == {"score"}
        and type(output["score"]) is int
        and 0 <= output["score"] <= 10
    )


def records(rows, pairs):
    planned = {(pair["id"], pair["epoch"]) for pair in pairs}
    checks, units = [], {}
    for row in rows:
        pair, epoch, condition = row["id"], row["epoch"], row["condition"]
        key = (pair, epoch)
        if key not in planned or type(epoch) is not int or condition not in ("A", "B"):
            raise ValueError("Unexpected response identity")
        unit = units.setdefault(key, {})
        if condition in unit:
            raise ValueError("Duplicate response identity")
        valid = valid_output(row["output"])
        unit[condition] = valid
        checks.append(
            {
                "id": f"{pair}/{condition}",
                "epoch": epoch,
                "error": False,
                "outcome": "pass" if valid else "fail",
            }
        )

    # A completely absent pair has no record. The independent plan still counts it.
    gaps = [
        {
            "id": pair,
            "epoch": epoch,
            "error": False,
            "outcome": "scored" if values == {"A": True, "B": True} else "unscored",
        }
        for (pair, epoch), values in sorted(units.items())
    ]
    return checks, gaps


def audit(name, scorer, planned, records, directory):
    source = directory / "audit.json"
    data = {
        "schema_version": 1,
        "run": {"id": name, "attempt": "1", "scorer": scorer},
        "planned": planned,
        "records": records,
    }
    payload = (json.dumps(data, sort_keys=True) + "\n").encode("utf-8")
    source.write_bytes(payload)
    result = subprocess.run(
        [sys.executable, "-I", "-B", "-m", "eval_coverage_check", "audit", str(source)],
        text=True,
        capture_output=True,
        timeout=15,
    )
    if result.returncode not in (0, 1):
        raise ValueError(f"Coverage CLI rejected input: {result.stderr.strip()}")
    receipt = json.loads(result.stdout)
    if receipt["source_sha256"] != hashlib.sha256(payload).hexdigest():
        raise ValueError("Receipt source digest mismatch")
    return {"exit": result.returncode, "receipt": receipt}


def replay(name, plan, rows):
    if __version__ != "0.4.2":
        raise ValueError("Use eval-coverage-check==0.4.2")
    calls, pairs = plan
    checks, gaps = records(rows, pairs)
    with tempfile.TemporaryDirectory() as folder:
        return {
            "schema_validity": audit(
                name, "schema_validity", calls, checks, Path(folder)
            ),
            "paired_gap": audit(name, "paired_gap", pairs, gaps, Path(folder)),
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--json", action="store_true", help="Print all four CLI receipts"
    )
    args = parser.parse_args()
    plan = freeze_plan()
    reports = {name: replay(name, plan, read_responses(name)) for name in FIXTURES}
    if args.json:
        print(json.dumps(reports, indent=2))
        return

    for name, report in reports.items():
        schema = report["schema_validity"]
        paired = report["paired_gap"]
        calls, pairs = schema["receipt"], paired["receipt"]
        checks, gaps = calls["states"], pairs["states"]
        print(
            f"{name}: {calls['record_present_cases']}/{calls['planned_cases']} responses present"
        )
        print(
            f"  Schema: {checks['pass']} passed, {checks['fail']} failed (CLI exit {schema['exit']})"
        )
        print(
            f"  Pairs: {gaps['scored']}/{pairs['planned_cases']} scored, "
            f"{gaps['explicit_unscored']} unscored, {gaps['missing_record']} missing "
            f"(CLI exit {paired['exit']})"
        )


if __name__ == "__main__":
    main()
