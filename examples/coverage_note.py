"""Print a counts-only Markdown note on matched coverage in two trusted Inspect logs."""

import argparse
import sys

from eval_coverage_check import InputError, check_pair

# A numeric grade is covered even though the pair check cannot compare it.
COVERED = {"pass", "fail", "scored"}

HELD = """\
Breakdown withheld. A run did not succeed, or a log has duplicate or unplanned records.

Run `eval-coverage-check inspect` on each log, resolve the hold, then rerun this note."""
GAPS = """\
Run `eval-coverage-check inspect` on each log to see why cases lack a usable score. \
Resolve or disclose the gaps before comparing quality."""
NOT_BINARY = """\
All cases have scores in both runs. The pair check withheld grades outside C/I. \
Compare those with a method suited to the scorer."""
READY = """\
All cases have scores in both runs. Run `eval-coverage-check pair` to review C/I changes before making \
a quality claim."""
REJECTED = """\
### Inspect coverage note

Input rejected. No counts available.

Run `eval-coverage-check pair` locally with the same arguments to see the reason."""


def coverage_note(result):
    """Use only counts and fixed text. The details contain private case IDs."""
    summary, rows = result["summary"], result["details"]
    planned = len(rows)
    lines = [
        "### Inspect coverage note",
        "",
        f"The pair check is **{summary['status']}** across the planned roster (n = **{planned}**).",
        "",
    ]
    if summary["status"] == "held":
        return "\n".join([*lines, HELD])

    pairs = [(row["before"] in COVERED, row["after"] in COVERED) for row in rows]
    both = pairs.count((True, True))
    if both < planned:
        action = GAPS
    elif summary["status"] != "complete":
        action = NOT_BINARY
    else:
        action = READY
    lines += [
        "| Coverage | Cases |",
        "| --- | ---: |",
        f"| Scored in both runs | {both} |",
        f"| Scored before only | {pairs.count((True, False))} |",
        f"| Scored after only | {pairs.count((False, True))} |",
        f"| Scored in neither | {pairs.count((False, False))} |",
        "",
        "Each planned ID and epoch counts once. Scored means one record with a score and no "
        "sample error. A wrong answer still counts as scored.",
        "",
        action,
    ]
    return "\n".join(lines)


class Parser(argparse.ArgumentParser):
    def error(self, message):
        # The default message can repeat a private argument.
        self.print_usage(sys.stdout)
        print("Expected exactly four arguments.")
        self.exit(2)


def main(argv=None):
    parser = Parser(
        description=__doc__,
        epilog="Exit 0 complete, 1 incomplete or held, 2 invalid input.",
    )
    for name, text in (
        ("before", "full Inspect JSON dump or .eval file"),
        ("after", "full Inspect JSON dump or .eval file"),
        ("plan", "independently planned JSON array of id and epoch pairs"),
        ("scorer", "exact scorer key"),
    ):
        parser.add_argument(name, help=text)
    args = parser.parse_args(argv)
    try:
        result = check_pair(args.before, args.after, args.plan, args.scorer)
    except (InputError, OSError):
        print(REJECTED)
        return 2
    print(coverage_note(result))
    return 0 if result["summary"]["status"] == "complete" else 1


if __name__ == "__main__":
    raise SystemExit(main())
