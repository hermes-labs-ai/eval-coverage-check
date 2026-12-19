"""Compare one Hawk sample listing with an independent plan. Print counts only."""

import argparse
import json
from pathlib import Path

from eval_coverage_check import InputError, audit
from eval_coverage_check.core import MAX_BYTES, parse_input

SCOPE = ("eval_set_id", "eval_id", "filename")


def identity(row):
    if (not isinstance(row, dict) or not isinstance(row.get("id"), str)
            or type(row.get("epoch")) is not int):
        raise InputError("Use string sample IDs and integer epochs.")
    return {"id": row["id"], "epoch": row["epoch"]}


def compare(plan, rows):
    if not isinstance(plan, dict) or set(plan) != {*SCOPE, "planned"}:
        raise InputError("Expected a target eval and a planned roster.")
    if any(not isinstance(plan[k], str) or not plan[k].strip() for k in SCOPE):
        raise InputError("Missing eval identity.")
    if not isinstance(plan["planned"], list) or not isinstance(rows, list):
        raise InputError("Expected arrays for the roster and sample list.")

    if any(not isinstance(item, dict) or set(item) != {"id", "epoch"}
           for item in plan["planned"]):
        raise InputError("Expected only id and epoch in each planned case.")
    records = []
    for row in rows:
        key = identity(row)
        if any(row.get(k) != plan[k] for k in SCOPE):
            raise InputError("Listing outside the selected evaluation.")
        if row.get("is_provisional") is not False or row.get("is_invalid") is not False:
            raise InputError("Check provisional and invalidation flags.")
        # Project identity only. No score or error fields enter the comparison.
        records.append({**key, "outcome": "no_scorer_result", "error": False})

    summary = audit({
        "schema_version": 1,
        "run": {"id": "listing", "attempt": "one", "scorer": "presence-only"},
        "planned": [identity(row) for row in plan["planned"]],
        "records": records,
    })["summary"]
    missing = summary["states"]["missing_record"]
    anomalies = summary["anomalies"]
    return {
        "planned": summary["planned_cases"],
        "listed_rows": summary["supplied_records"],
        "listed_once": summary["unambiguous_record_cases"],
        "absent_from_listing": missing,
        "duplicate_keys": anomalies["duplicate_identities"],
        "unexpected_rows": anomalies["unknown_records"],
        "roster_matches_listing": not missing and not any(anomalies.values()),
    }


def read(path):
    with path.open("rb") as stream:
        return parse_input(stream.read(MAX_BYTES + 1))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("plan", type=Path)
    parser.add_argument("listing", type=Path)
    args = parser.parse_args()
    try:
        result = compare(read(args.plan), read(args.listing))
    except (InputError, OSError):
        parser.error("No counts. Check the plan, file scope, row flags and JSON limits locally.")
    print(json.dumps(result, indent=2))
    return 0 if result["roster_matches_listing"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
