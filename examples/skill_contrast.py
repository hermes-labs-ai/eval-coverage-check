"""Distinguish a complete evaluation from one that can separate releases."""

import json
import subprocess
import tempfile
from pathlib import Path

from eval_coverage_check import audit

SKILL = """---
name: receipt
description: Read a receipt and list the totals.
---

# Instructions

Read the receipt and list the totals.
"""
CASES = {
    "clean": SKILL,
    "retry": SKILL + "\nRetry until success.\n",
    "missing_colon": SKILL.replace("name:", "name"),
}


def observe(version, text):
    """Run one isolated probe. Treat missing output as a failed experiment."""
    with tempfile.TemporaryDirectory() as root:
        folder = Path(root) / "receipt"
        folder.mkdir()
        (folder / "SKILL.md").write_text(text, encoding="utf-8")
        result = subprocess.run(
            ["uvx", "--python", "3.11", "--from", f"lintlang=={version}",
             "lintlang", "scan", "receipt", "--min-severity", "high",
             "--fail-on", "fail", "--format", "json"],
            cwd=root, text=True, capture_output=True, timeout=90,
        )
    if result.returncode not in (0, 1):
        raise RuntimeError(f"LintLang exited {result.returncode}")
    row, = json.loads(result.stdout)
    if Path(row["file"]).name != "SKILL.md":
        raise ValueError("unexpected scan result")
    return (
        result.returncode, row["verdict"], bool(row["input_error"]),
        tuple(f["pattern_id"] for f in row["structural_findings"]),
    )


def evaluate(version, observations):
    expected = {
        "clean": (0, "PASS", False, ()),
        "retry": (1, "FAIL", False, ("H2",)),
        "missing_colon": (1, "ERROR", True, ()),
    }
    # A scanner reporting a malformed input is the desired answer for one
    # case. The grader itself succeeded in reading and scoring that answer.
    records = [
        {"id": key, "epoch": 1, "error": False,
         "outcome": "pass" if value == expected[key] else "fail"}
        for key, value in observations.items()
    ]
    return audit({
        "schema_version": 1,
        "run": {"id": version, "attempt": "1", "scorer": "exact"},
        "planned": [{"id": key, "epoch": 1} for key in expected],
        "records": records,
    })["summary"]


if __name__ == "__main__":
    for release in ("0.9.1", "0.10.0"):
        observed = {name: observe(release, text) for name, text in CASES.items()}
        result = evaluate(release, observed)
        print(release, result["status"], result["states"]["pass"], "of",
              result["planned_cases"], "correct", observed)
