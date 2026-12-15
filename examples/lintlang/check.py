"""Check a frozen path list against one or two LintLang 0.10.0 JSON scans."""

import argparse
import json
import sys
from hashlib import sha256
from pathlib import Path

from eval_coverage_check import InputError, audit
from eval_coverage_check.core import MAX_BYTES, MAX_CASES, compare, parse_input

# A line count or a number of described tools alone is not a primary surface.
SURFACES = {
    "instructions", "system_prompt", "messages", "schemas", "tools",
    "skill_description", "python_prompts", "python_thresholds",
}
LEVELS = {"info", "low", "medium", "high", "critical"}


def require(condition):
    if not condition:
        raise InputError("Unsupported plan or scan.")


def path_id(value):
    # Exact identity, independent of the filesystem on the review machine.
    require(isinstance(value, str) and value.isprintable() and "\\" not in value
            and ":" not in value and all(p not in ("", ".", "..") for p in value.split("/")))
    return value


def record(row):
    require(isinstance(row, dict))
    result = {"id": path_id(row["file"]), "epoch": 1, "error": False, "outcome": "unscored"}
    verdict = row["verdict"]
    error, skipped = row["input_error"], row["skipped"]
    for reason in (error, skipped):
        require(reason is None or isinstance(reason, str) and reason.strip())
    notes, counts, findings = row["not_inspected"], row["inspected"], row["structural_findings"]
    require(isinstance(notes, list) and all(isinstance(n, str) for n in notes))
    require(isinstance(counts, dict) and all(type(n) is int and n >= 0 for n in counts.values()))
    require(isinstance(findings, list))
    levels = set()
    for finding in findings:
        require(isinstance(finding, dict) and finding["severity"] in LEVELS)
        levels.add(finding["severity"])
    suppressed = 0
    if "baseline" in row:
        suppressed = row["baseline"]["suppressed"]
        require(type(suppressed) is int and suppressed >= 0)

    if error is not None:
        require(verdict == "ERROR")
        result["error"] = True
        return result
    if skipped is not None:
        require(verdict == "SKIPPED")
        return result

    expected = "FAIL" if levels & {"high", "critical"} else "REVIEW" if "medium" in levels else "PASS"
    require(verdict == expected)
    if notes or suppressed or not any(counts.get(k, 0) for k in SURFACES):
        return result
    # Mirror --fail-on review. A failed check still supplies a score.
    result["outcome"] = "pass" if verdict == "PASS" else "fail"
    return result


def normalize(plan, report):
    paths = parse_input(plan)
    rows = parse_input(report)
    require(isinstance(paths, list) and 1 <= len(paths) <= MAX_CASES)
    require(isinstance(rows, list) and len(rows) <= MAX_CASES)
    return {
        "schema_version": 1,
        "run": {"id": sha256(report).hexdigest(), "attempt": "1",
                "scorer": "LintLang review threshold"},
        "planned": [{"id": path_id(path), "epoch": 1} for path in paths],
        # Preserve duplicates and unplanned records so the checker can hold them.
        "records": [record(row) for row in rows],
    }


def side(plan, report):
    run = normalize(plan, report)
    result = audit(run)
    result["summary"].update(
        roster_sha256=sha256(plan).hexdigest(),
        source_log_sha256=sha256(report).hexdigest(),
    )
    return run, result


def read(path):
    require(path.is_file())
    with path.open("rb") as source:
        return source.read(MAX_BYTES + 1)


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("plan", type=Path, help="Reviewed JSON array of repository-relative paths")
    cli.add_argument("before", type=Path, help="Full scan JSON, not Code Quality findings")
    cli.add_argument("after", type=Path, nargs="?", help="Second full scan using the same settings")
    cli.add_argument("--fail-on-regression", action="store_true",
                     help="Exit 3 on any pass to fail in a complete pair")
    view = cli.add_mutually_exclusive_group()
    view.add_argument("--cases", action="store_true", help="Include local states by plan position")
    view.add_argument("--normalized", action="store_true",
                      help="For one scan, output a schema-v1 run containing private paths")
    args = cli.parse_args(argv)
    if args.fail_on_regression and args.after is None:
        cli.error("--fail-on-regression needs two scans")
    if args.normalized and args.after is not None:
        cli.error("--normalized needs one scan")
    try:
        plan = read(args.plan)
        run, receipt = side(plan, read(args.before))
        if args.after is not None:
            _, second = side(plan, read(args.after))
            receipt = compare(receipt, second)
        summary = receipt["summary"]
        output = summary
        if args.cases:
            output = {**summary, "cases": [
                {"position": i, **{k: v for k, v in row.items() if k in ("state", "before", "after", "transition")}}
                for i, row in enumerate(receipt["details"], 1)
            ]}
        if args.normalized:
            output = run
        text = json.dumps(output, allow_nan=False, indent=None if args.normalized else 2)
        if args.normalized:
            require(len(text) + 1 <= MAX_BYTES)
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        # Parser exceptions and filenames can include private source.
        print("Invalid input. Check the path plan and full LintLang JSON format.", file=sys.stderr)
        return 2
    print(text)
    if summary["status"] != "complete":
        return 1
    return 3 if args.fail_on_regression and summary["ci"] else 0


if __name__ == "__main__":
    sys.exit(main())
