"""File APIs hash the same bytes that the checker consumes."""

from hashlib import sha256
from pathlib import Path

from .core import MAX_BYTES, MAX_LOG_BYTES, InputError, audit, compare, parse_input
from .inspect import inspect_log

PathLike = str | Path


def _read(path: PathLike, limit: int) -> bytes:
    source = Path(path)
    if not source.is_file():
        raise InputError("Expected a local regular file.")
    with source.open("rb") as file:
        data = file.read(limit + 1)
    if len(data) > limit:
        raise InputError(f"Input exceeds {limit // 2**20} MiB.")
    return data


def check(source: PathLike) -> dict:
    """Audit a normalized JSON file."""
    data = _read(source, MAX_BYTES)
    result = audit(parse_input(data))
    result["summary"]["source_sha256"] = sha256(data).hexdigest()
    return result


def _side(log: PathLike, planned: list, scorer: str) -> tuple[dict, str]:
    data = _read(log, MAX_LOG_BYTES)
    result = inspect_log(
        data, planned, scorer, native=Path(log).suffix.lower() == ".eval"
    )
    return result, sha256(data).hexdigest()


def check_inspect(log: PathLike, roster: PathLike, scorer: str) -> dict:
    """Audit one full Inspect JSON dump or .eval file against a frozen roster."""
    plan = _read(roster, MAX_BYTES)
    result, digest = _side(log, parse_input(plan), scorer)
    result["summary"].update(
        source_log_sha256=digest, roster_sha256=sha256(plan).hexdigest()
    )
    return result


def check_pair(
    before: PathLike, after: PathLike, roster: PathLike, scorer: str
) -> dict:
    """Count C/I transitions on a single plan, in before-to-after order."""
    plan = _read(roster, MAX_BYTES)
    planned = parse_input(plan)
    left, old = _side(before, planned, scorer)
    right, new = _side(after, planned, scorer)
    result = compare(left, right)
    result["summary"].update(
        before_log_sha256=old,
        after_log_sha256=new,
        roster_sha256=sha256(plan).hexdigest(),
    )
    return result
