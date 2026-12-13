"""Audit one Promptfoo 0.127.0 Echo run of the catalog example."""

import argparse
import json
import sys
from hashlib import sha256
from pathlib import Path

from eval_coverage_check import audit
from eval_coverage_check.core import MAX_BYTES, parse_input


def require(condition):
    if not condition:
        raise ValueError("Unsupported or inconsistent evidence")


def record(row, assertion, prompt_id):
    case_id = row["vars"]["case_id"]
    require(isinstance(case_id, str) and case_id == row["testCase"]["vars"]["case_id"])
    require(row["provider"]["id"] == "echo" and row["response"].get("error") is None)
    require(row["promptId"] == prompt_id and type(row["promptIdx"]) is int)
    require(row["prompt"]["label"] == "{{catalog}}" and row["promptIdx"] == 0)
    require(row["testCase"]["assert"] == [assertion])

    # A failed assertion can populate row.error. Verify the grade and diagnostic
    # together so a provider error cannot silently turn into a scored failure.
    grade = row["gradingResult"]
    (component,) = grade["componentResults"]
    passed = row["success"]
    require(type(passed) is bool and grade["pass"] is passed)
    require(component["assertion"] == assertion and component["pass"] is passed)
    require(
        type(row["failureReason"]) is int and row["failureReason"] == int(not passed)
    )
    for part in (row, grade, component):
        require(type(part["score"]) in (int, float) and part["score"] == int(passed))
    if passed:
        require(row.get("error") in (None, ""))
    else:
        require(isinstance(row["error"], str) and row["error"])
        require(row["error"] == grade["reason"] == component["reason"])
    return {
        "id": case_id,
        "epoch": 1,
        "outcome": "pass" if passed else "fail",
        "error": False,
    }


def check(export, roster):
    source, planned = parse_input(export), parse_input(roster)
    require(source["metadata"]["promptfooVersion"] == "0.127.0")
    options = source["runtimeOptions"]
    require(
        options["eventSource"] == "cli"
        and type(options["repeat"]) is int
        and options["repeat"] == 1
    )
    config = source["config"]
    require(config["providers"] == ["echo"] and config["prompts"] == ["{{catalog}}"])
    (assertion,) = config["defaultTest"]["assert"]
    require(assertion["type"] == "is-json")
    results = source["results"]
    require(results["version"] == 3 and isinstance(results["results"], list))
    require(all(isinstance(case["id"], str) and case["epoch"] == 1 for case in planned))
    (prompt,) = results["prompts"]
    require(prompt["provider"] == "echo" and prompt["raw"] == "{{catalog}}")
    require(isinstance(prompt["id"], str) and prompt["id"])
    records = [record(row, assertion, prompt["id"]) for row in results["results"]]
    passes = sum(row["outcome"] == "pass" for row in records)
    counts = {"successes": passes, "failures": len(records) - passes, "errors": 0}
    for key, count in counts.items():
        value = results["stats"][key]
        require(type(value) is int and value == count)

    # Preserve every row, including unknown and duplicate case IDs.
    result = audit(
        {
            "schema_version": 1,
            "run": {"id": source["evalId"], "attempt": "1", "scorer": "is-json"},
            "planned": planned,
            "records": records,
        }
    )
    return {
        **result["summary"],
        "adapter": "Promptfoo 0.127.0 Echo example",
        "source_log_sha256": sha256(export).hexdigest(),
        "roster_sha256": sha256(roster).hexdigest(),
    }


def read(path):
    if not path.is_file():
        raise ValueError("Expected a regular file")
    with path.open("rb") as stream:
        return stream.read(MAX_BYTES + 1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("export", type=Path)
    parser.add_argument("roster", type=Path)
    args = parser.parse_args()
    try:
        summary = check(read(args.export), read(args.roster))
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        print(
            "Invalid input or unsupported Promptfoo export. Check the example constraints.",
            file=sys.stderr,
        )
        sys.exit(2)
    print(json.dumps(summary, indent=2))
    sys.exit(0 if summary["status"] == "complete" else 1)
