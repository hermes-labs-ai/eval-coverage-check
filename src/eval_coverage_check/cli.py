"""Command line for aggregate receipts."""

import argparse
import json
import sys

from .review import markdown
from . import InputError, __version__, check, check_inspect, check_pair


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="eval-coverage-check",
        description="Check planned evaluation cases against recorded score evidence locally.",
        epilog="Exit 0 complete (even with failures), 1 held or incomplete, 2 invalid input, 3 flagged regression.",
    )
    parser.add_argument("--version", action="version", version=__version__)
    commands = parser.add_subparsers(required=True)
    for name, function, help_text, fields in (
        ("audit", check, "Audit normalized JSON from one producer", ["source"]),
        (
            "inspect",
            check_inspect,
            "Check one Inspect log",
            ["log", "roster", "scorer"],
        ),
        (
            "pair",
            check_pair,
            "Compare Inspect C/I labels",
            ["before", "after", "roster", "scorer"],
        ),
    ):
        command = commands.add_parser(name, help=help_text, description=help_text)
        command.set_defaults(function=function)
        command.add_argument(
            "--markdown",
            action="store_true",
            help="Print a review note with a synthetic replay link instead of JSON. "
            "The link discloses aggregate counts and status.",
        )
        if name == "pair":
            command.add_argument(
                "--fail-on-regression",
                action="store_true",
                help="Exit 3 for any C to I change in a complete comparison.",
            )
        for field in fields:
            command.add_argument(
                field,
                help={
                    "source": "normalized schema v1 JSON",
                    "roster": "independently planned JSON array of id and epoch pairs",
                    "scorer": "exact scorer key",
                }.get(
                    field,
                    "full Inspect JSON dump or .eval file (requires inspect extra)",
                ),
            )
    arguments = vars(parser.parse_args(argv))
    review = arguments.pop("markdown")
    strict = arguments.pop("fail_on_regression", False)
    function = arguments.pop("function")
    try:
        summary = function(**arguments)["summary"]
    except InputError as error:
        print(f"Coverage input rejected: {error}", file=sys.stderr)
        return 2
    except OSError:
        print("Cannot read local input.", file=sys.stderr)
        return 2
    if review:
        print(markdown(summary), end="")
    else:
        print(json.dumps(summary, indent=2, allow_nan=False))
    if summary["status"] != "complete":
        return 1
    return 3 if strict and summary["ci"] else 0
