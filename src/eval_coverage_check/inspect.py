"""Read one local Inspect run without combining attempts or computing metrics."""

import re
from io import BytesIO
from math import isinf, isnan
from zipfile import ZipFile

from ._version import VERSION
from .core import MAX_CASES, MAX_LOG_BYTES, InputError, audit, parse_input, safe_integer

# Each entry was checked against real logs from that release. Keep the list in
# step with browser/inspect-json.mjs.
_VERSIONS = ("0.3.295", "0.3.297", "0.3.298", "0.3.299")
_SUPPORTED = f"{', '.join(_VERSIONS[:-1])} or {_VERSIONS[-1]}"


def _object(value, label):
    if not isinstance(value, dict):
        raise InputError(f"Expected an object for {label}.")
    return value


def _require_supported(log):
    """Return the producer version, or refuse a log that no one has tested."""
    found = log.get("version")
    if found != 2:
        label = int(found) if safe_integer(found) else "unknown"
        raise InputError(f"Expected Inspect log format 2. This log has format {label}.")
    packages = _object(
        _object(log.get("eval"), "Inspect eval").get("packages"), "Inspect packages"
    )
    version = packages.get("inspect_ai")
    if version not in _VERSIONS:
        # Show only the public version number. A local label such as
        # 0.3.299+client can name a customer or project in CI logs.
        named = isinstance(version, str) and re.fullmatch(
            r"([0-9]{1,9}(?:\.[0-9]{1,9}){1,3}"
            r"(?:(?:a|b|rc)[0-9]{1,9})?(?:\.post[0-9]{1,9})?(?:\.dev[0-9]{1,9})?)(\+[\s\S]*)?",
            version,
        )
        source = (
            f"{'a local build of ' if named[2] else ''}Inspect AI {named[1]}"
            if named
            else "an unknown Inspect AI version"
        )
        raise InputError(
            f"This log comes from {source}. "
            f"Eval Coverage Check {VERSION} supports Inspect AI {_SUPPORTED}. "
            "Other versions are refused because a wrong count is worse than no count. "
            "Keep this log and look for a newer release at "
            "https://github.com/hermes-labs-ai/eval-coverage-check/releases, "
            "or run the evaluation again with a supported version. "
            "Exporting the log again does not change its version."
        )
    return version


def _count(value):
    if value is None:
        return None
    if not safe_integer(value) or value < 0:
        raise InputError("Expected a nonnegative safe integer for an Inspect count.")
    return int(value)


def _read_eval(data):
    try:
        from inspect_ai.log import read_eval_log
    except ImportError:
        raise InputError(
            "For .eval files install eval-coverage-check[inspect] on Python 3.11+."
        ) from None

    try:
        # Inspect resolves repeated member names to the last entry. Decline
        # ambiguous evidence before this can silently select a retry.
        with ZipFile(BytesIO(data)) as archive:
            # Name an unsupported producer before its samples can fail to parse.
            members = sorted(
                archive.infolist(), key=lambda member: member.filename != "header.json"
            )
            if sum(m.file_size for m in members) > MAX_LOG_BYTES:
                raise InputError("Expanded .eval archive exceeds 20 MiB.")
            if len(set(archive.namelist())) != len(members):
                raise InputError("Duplicate archive members in .eval file.")
            for member in members:
                if member.filename.endswith(".json"):
                    # Reject duplicate keys before model validation discards them.
                    item = parse_input(archive.read(member), native=True)
                    if member.filename == "header.json":
                        # Inspect can supply a missing version or coerce "2" to 2.
                        if type(item.get("version")) is not int or item["version"] != 2:
                            raise InputError(
                                "Expected explicit .eval format version 2."
                            )
                        if item.get("invalidated", False) is not False:
                            raise InputError(
                                "Invalidated Inspect logs are unsupported."
                            )
                        _require_supported(item)
                    # The model can coerce booleans or strings to integers.
                    if member.filename.startswith("samples/") and (
                        type(item.get("id")) not in (int, str)
                        or type(item.get("epoch")) is not int
                    ):
                        raise InputError("Invalid .eval sample identity.")
            if "header.json" not in archive.namelist():
                raise InputError("Expected a finalized .eval header.")
        log = read_eval_log(BytesIO(data), format="eval")
        # Python mode retains NaN for Score.unscored(). Avoid serializing
        # messages, events, attachments, and other unrelated log fields.
        return log.model_dump(
            mode="python",
            include={
                "version": True,
                "status": True,
                "invalidated": True,
                "eval": {"run_id", "eval_id", "packages", "scorers"},
                "results": {"total_samples", "completed_samples"},
                "total_samples": True,
                "samples": {
                    "__all__": {"id", "epoch", "scores", "error", "invalidation"}
                },
            },
        )
    except InputError:
        raise
    except Exception:  # noqa: BLE001
        # Native exceptions may include arbitrary excerpts from a sensitive log.
        raise InputError("Could not read the local Inspect .eval archive.") from None


def _outcome(scores, scorer):
    if scorer not in scores:
        return "no_scorer_result"
    value = _object(scores[scorer], "selected score").get("value")
    if isinstance(value, int):
        # The browser parses JSON numbers as IEEE-754 binary64.
        try:
            float(value)
        except OverflowError:
            raise InputError("Inspect score exceeds the supported range.") from None
    if value is None or (isinstance(value, float) and isinf(value)):
        raise InputError("Null, missing or infinite Inspect score value.")
    if isinstance(value, float) and isnan(value):
        return "unscored"
    if value == "C":
        return "pass"
    if value == "I":
        return "fail"
    return "scored"


def inspect_log(data: bytes, planned: list, scorer: str, *, native=False) -> dict:
    """Audit a full Inspect JSON dump or, with native=True, a local .eval archive."""
    if not isinstance(data, bytes) or len(data) > MAX_LOG_BYTES:
        raise InputError("Expected up to 20 MiB of Inspect log bytes.")
    if not isinstance(scorer, str):
        raise InputError("Expected a scorer name.")
    log = _object(
        _read_eval(data) if native else parse_input(data, native=True), "Inspect log"
    )
    version = _require_supported(log)
    spec = log["eval"]
    if log.get("invalidated", False) is not False:
        raise InputError("Invalidated Inspect logs are unsupported.")
    samples = log.get("samples")
    if not isinstance(samples, list) or len(samples) > MAX_CASES:
        raise InputError("Expected a full Inspect log with at most 10,000 samples.")
    declarations = spec.get("scorers")
    if not isinstance(declarations, list):
        raise InputError("Missing Inspect scorer declarations.")
    known = set()
    for declaration in declarations:
        _object(declaration, "scorer declaration")
        alias = declaration.get("score_name")
        name = alias or declaration.get("name")
        if (alias is not None and not isinstance(alias, str)) or not isinstance(
            name, str
        ):
            raise InputError("Invalid Inspect scorer declaration.")
        # With repeated declarations, Inspect can allocate a suffix per
        # sample. A single key may then combine different scoring passes.
        if name in known and scorer.startswith(name):
            suffix = scorer[len(name):]
            if not suffix or (
                suffix.isascii() and suffix.isdigit() and suffix[0] != "0"
            ):
                raise InputError(
                    "Repeated Inspect scorer name. Use a log with distinct score names."
                )
        known.add(name)

    records = []
    for sample in samples:
        _object(sample, "Inspect sample")
        if sample.get("invalidation") is not None:
            raise InputError("Invalidated Inspect samples are unsupported.")
        error = sample.get("error")
        if error is not None and not isinstance(error, (str, dict)):
            raise InputError("Invalid Inspect sample error.")
        scores = sample.get("scores")
        scores = {} if scores is None else _object(scores, "Inspect scores")
        known.update(scores)
        records.append(
            {
                "id": sample.get("id"),
                "epoch": sample.get("epoch"),
                "outcome": _outcome(scores, scorer),
                "error": error is not None,
            }
        )
    if scorer not in known:
        raise InputError("Selected scorer does not exist in this log.")
    results = log.get("results")
    results = {} if results is None else _object(results, "Inspect results")
    completed = _count(results.get("completed_samples"))
    if not records and completed:
        raise InputError("Log claims completed samples but contains no records.")
    total = results.get("total_samples")
    status = log.get("status")
    result = audit(
        {
            "schema_version": 1,
            "run": {
                "id": spec.get("run_id"),
                "attempt": spec.get("eval_id"),
                "scorer": scorer,
                "status": status,
            },
            "planned": planned,
            "records": records,
        }
    )
    result["summary"]["native"] = {
        "status": status,
        "total_samples": _count(log.get("total_samples") if total is None else total),
        "completed_samples": completed,
    }
    source = ".eval archive" if native else "full native JSON dump"
    result["summary"]["adapter"] = (
        f"inspect-ai/{version} {source}; no retry selection or native metric recomputation"
    )
    return result
