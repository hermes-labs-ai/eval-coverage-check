"""Deterministic coverage accounting shared by all Python producers."""

from __future__ import annotations

import json
import math
import re
from collections import defaultdict

from ._version import VERSION

MAX_BYTES = 2 * 1024 * 1024
MAX_LOG_BYTES = 20 * 1024 * 1024
MAX_CASES = 10_000

_OUTCOMES = ("pass", "fail", "scored", "unscored", "no_scorer_result")
_STATES = (
    "pass",
    "fail",
    "scored",
    "explicit_unscored",
    "no_scorer_result",
    "error_with_score",
    "error_with_unscored",
    "error_without_score",
    "missing_record",
    "ambiguous_record",
)


class InputError(ValueError):
    """Rejected evidence. No receipt should be emitted."""


def _unique_object(pairs: list) -> dict:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise InputError("Duplicate JSON object key.")
    return result


def _reject_constant(_: str):
    raise InputError("Nonfinite numbers require a native Inspect dump.")


def _integer(token: str) -> int | float:
    # Preserve signed zero. Integers longer than any safe ID can follow
    # browser number semantics without unbounded bigint conversion.
    if token == "-0" or len(token) > 17:
        return float(token)
    return int(token)


def _expand_inf(text: str) -> str:
    """Inspect can emit bare Inf. Leave all quoted strings untouched."""
    tokens = re.compile(r'"|Inf\b')
    start = pos = 0
    parts = []
    while match := tokens.search(text, pos):
        if match[0] == '"':
            _, pos = json.decoder.scanstring(text, match.end())
        else:
            parts.append(text[start : match.end()])
            parts.append("inity")
            start = pos = match.end()
    parts.append(text[start:])
    return "".join(parts)


def _check_depth(value, depth: int = 0) -> None:
    if depth > 40:
        raise InputError("JSON nesting exceeds 40 levels.")
    if isinstance(value, (list, dict)):
        for item in value.values() if isinstance(value, dict) else value:
            _check_depth(item, depth + 1)


def parse_input(data: bytes, *, native: bool = False):
    """Decode bounded UTF-8 JSON, preserving negative zero for ID validation."""
    if not isinstance(data, bytes):
        raise InputError("Expected UTF-8 bytes.")
    if len(data) > (MAX_LOG_BYTES if native else MAX_BYTES):
        raise InputError("Input exceeds the supported size limit.")
    try:
        text = data.decode("utf-8-sig")
        if native and "Inf" in text:
            text = _expand_inf(text)
        value = json.loads(
            text,
            object_pairs_hook=_unique_object,
            parse_int=_integer,
            parse_constant=float if native else _reject_constant,
        )
    except InputError:
        raise
    except (ValueError, RecursionError):
        raise InputError("Invalid UTF-8 JSON input.") from None
    _check_depth(value)
    return value


def safe_integer(value) -> bool:
    """Match JavaScript Number.isSafeInteger, excluding Python booleans."""
    return (
        type(value) is int or (type(value) is float and value.is_integer())
    ) and abs(value) < 2**53


def _label(value, location: str) -> None:
    # Match ECMAScript trim and its 200 UTF-16 code unit limit.
    if (
        not isinstance(value, str)
        or len(value) > 200
        or len(value.encode("utf-16-le", "surrogatepass")) > 400
        or not value.replace("\ufeff", " ").replace("\x85", "_").strip()
        or re.search(r"[\x00-\x1f\x7f]", value)
    ):
        raise InputError(
            f"{location}: expected nonblank text up to 200 characters without controls."
        )


def _object(value, location: str, required: set, optional: tuple = ()) -> None:
    if (
        not isinstance(value, dict)
        or not required <= value.keys()
        or value.keys() - required - set(optional)
    ):
        raise InputError(
            f"{location}: expected fields {', '.join(sorted(required))}"
            + (f" (optional {', '.join(optional)})" if optional else "")
            + "."
        )


def _identity(row: dict, location: str) -> tuple:
    case, epoch = row["id"], row["epoch"]
    if isinstance(case, str):
        _label(case, f"{location}.id")
    elif not safe_integer(case) or (case == 0 and math.copysign(1, case) < 0):
        raise InputError(
            f"{location}.id: expected text or a safe integer other than negative zero."
        )
    if not safe_integer(epoch) or epoch < 1:
        raise InputError(f"{location}.epoch: expected a positive safe integer.")
    return case, epoch


def _state(rows: list) -> str:
    if not rows:
        return "missing_record"
    if len(rows) > 1:
        return "ambiguous_record"
    outcome = rows[0]["outcome"]
    if rows[0]["error"]:
        if outcome == "unscored":
            return "error_with_unscored"
        if outcome == "no_scorer_result":
            return "error_without_score"
        return "error_with_score"
    return "explicit_unscored" if outcome == "unscored" else outcome


def audit(input: dict) -> dict:
    """Audit a normalized schema-v1 input. Only the summary excludes case IDs."""
    _object(input, "input", {"schema_version", "run", "planned", "records"})
    version = input["schema_version"]
    if not safe_integer(version) or version != 1:
        raise InputError("schema_version must be 1.")
    run = input["run"]
    _object(run, "run", {"id", "attempt", "scorer"}, ("status",))
    for name in ("id", "attempt", "scorer"):
        _label(run[name], f"run.{name}")
    if run.get("status", "success") not in ("success", "error", "cancelled", "started"):
        raise InputError("run.status: expected success, error, cancelled or started.")

    roster, records = input["planned"], input["records"]
    if not isinstance(roster, list) or not 1 <= len(roster) <= MAX_CASES:
        raise InputError("planned must contain 1 to 10,000 cases.")
    if not isinstance(records, list) or len(records) > MAX_CASES:
        raise InputError("records must contain at most 10,000 records.")
    planned = {}
    for index, row in enumerate(roster):
        location = f"planned[{index}]"
        _object(row, location, {"id", "epoch"})
        key = _identity(row, location)
        if key in planned:
            raise InputError(f"{location}: duplicate planned identity.")
        planned[key] = row

    observed = defaultdict(list)
    unknown = 0
    for index, row in enumerate(records):
        location = f"records[{index}]"
        _object(row, location, {"id", "epoch", "outcome", "error"})
        key = _identity(row, location)
        if row["outcome"] not in _OUTCOMES:
            raise InputError(f"{location}.outcome: expected {', '.join(_OUTCOMES)}.")
        if not isinstance(row["error"], bool):
            raise InputError(f"{location}.error: expected an explicit boolean.")
        if key not in planned:
            unknown += 1
        observed[key].append(row)

    states = dict.fromkeys(_STATES, 0)
    details = []
    for key, row in planned.items():
        state = _state(observed.get(key, []))
        states[state] += 1
        details.append({**row, "state": state})

    duplicates = sum(len(rows) > 1 for rows in observed.values())
    scored = states["pass"] + states["fail"] + states["scored"]
    present = len(planned) - states["missing_record"]
    status = "complete" if scored == len(planned) else "incomplete"
    if unknown or duplicates or run.get("status", "success") != "success":
        status = "held"
    summary = {
        "report_schema_version": 1,
        "checker": f"hermes-eval-coverage/{VERSION}",
        "status": status,
        "run_status": run.get("status", "not_supplied"),
        "planned_cases": len(planned),
        "supplied_records": len(records),
        "record_present_cases": present,
        "unambiguous_record_cases": present - states["ambiguous_record"],
        "score_without_error_cases": scored,
        "score_with_error_cases": states["error_with_score"],
        "states": states,
        "anomalies": {
            "unknown_records": unknown,
            "duplicate_identities": duplicates,
            "duplicate_extra_records": len(records) - len(observed),
        },
        "boundary": (
            "Coverage accounting only. Outcomes are supplied by the producer. "
            "No correctness, safety, or accuracy determination. One run, attempt, and scorer "
            "per input; attempts must not be merged. Export excludes case IDs, run metadata, and raw content."
        ),
    }
    return {"summary": summary, "details": details}


def compare(before: dict, after: dict) -> dict:
    """Compare two audit results generated against the same ordered roster."""
    left, right = before["details"], after["details"]
    if not left or len(left) != len(right):
        raise InputError("Both audits must use the same nonempty roster.")
    held = any(side["summary"]["status"] == "held" for side in (before, after))
    counts = dict.fromkeys(("cc", "ci", "ic", "ii", "missing", "withheld"), 0)
    labels = {"pass": "c", "fail": "i"}
    details = []
    for a, b in zip(left, right):
        if (a["id"], a["epoch"]) != (b["id"], b["epoch"]):
            raise InputError("Both audits must use the same ordered roster.")
        old, new = a["state"], b["state"]
        if "missing_record" in (old, new):
            kind = "missing"
        elif held or old not in labels or new not in labels:
            kind = "withheld"
        else:
            kind = labels[old] + labels[new]
        counts[kind] += 1
        details.append(
            {
                "id": a["id"],
                "epoch": a["epoch"],
                "before": old,
                "after": new,
                "transition": kind,
            }
        )
    status = "incomplete" if counts["missing"] or counts["withheld"] else "complete"
    summary = {
        "report_schema_version": 1,
        "status": "held" if held else status,
        "planned_cases": len(details),
        **counts,
        "before": before["summary"],
        "after": after["summary"],
        "boundary": (
            "Supplied C/I labels only, in before-to-after order. Missing means either record is absent. "
            "A hold withholds all present pairs. No check of task or scorer equivalence, correctness, "
            "or statistical significance."
        ),
    }
    return {"summary": summary, "details": details}
