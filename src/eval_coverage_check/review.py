"""Markdown for a reviewer, projected from the checker's aggregate result."""

import json
from urllib.parse import quote

from .core import _STATES

_SINGLE = "https://hermes-labs-ai.github.io/eval-coverage-check-action/#counts="
_PAIR = "https://hermes-labs.ai/research/examples/eval-coverage-check/index.html#pair="
_ANOMALIES = ("unknown_records", "duplicate_identities", "duplicate_extra_records")
_CHANGES = ("cc", "ci", "ic", "ii", "missing", "withheld")


def markdown(summary: dict) -> str:
    """Use only internally computed counts and fixed vocabulary, never raw fields."""
    paired = "before" in summary
    if paired:
        counts = {key: summary[key] for key in _CHANGES}
        if summary["status"] == "held":
            counts["held"] = True
        total = sum(summary[key] for key in _CHANGES[:4])
        headline = f"{total} of {summary['planned_cases']} planned cases comparable"
        breakdown = (
            f"Correct → incorrect **{counts['ci']}** · Incorrect → correct **{counts['ic']}**\n\n"
            f"Both correct **{counts['cc']}** · Both incorrect **{counts['ii']}** · "
            f"Missing **{counts['missing']}** · Withheld **{counts['withheld']}**"
        )
        note = (
            "These are supplied C/I labels. The example reproduces transition totals "
            "and the hold decision. It cannot recover individual records or reasons for missing scores."
        )
        base = _PAIR
    else:
        counts = {key: summary["states"][key] for key in _STATES}
        counts.update({key: summary["anomalies"][key] for key in _ANOMALIES})
        headline = (
            f"{summary['score_without_error_cases']} of {summary['planned_cases']} "
            "planned cases scored without error"
        )
        breakdown = " · ".join(
            f"{key.replace('_', ' ')} **{n}**" for key, n in counts.items() if n
        )
        status = summary["run_status"]
        if status in ("error", "started", "cancelled"):
            counts["run_status"] = status
        note = "A failed answer still counts as scored. Check missing records against the plan."
        if status == "not_supplied":
            note += " Run status was omitted. The example assumes success."
        else:
            note += f" Run status was {status}."
        base = _SINGLE
    compact = {key: value for key, value in counts.items() if value}
    url = base + quote(json.dumps(compact, separators=(",", ":")), safe="")
    return (
        f"### Evaluation coverage · {summary['status']}\n\n**{headline}**\n\n"
        f"{breakdown}\n\n{note}\n\n"
        f"[Replay with synthetic data]({url})\n\n"
        "Anyone with this link can read the counts and status. Review them before sharing.\n"
    )
