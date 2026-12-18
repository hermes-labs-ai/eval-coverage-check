"""Exercise the handoff as a reader would, with two local Inspect dumps."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "examples" / "coverage_note.py"
PLAN = [
    {"id": 1, "epoch": 1},
    {"id": "1", "epoch": 1},
    {"id": 1, "epoch": 2},
    {"id": "private-id", "epoch": 1},
]


def dump(values, status="success"):
    samples = []
    for key, value in zip(PLAN, values):
        row = {**key, "input": "private prompt", "scores": {}}
        if value is not None:
            row["scores"]["private-scorer"] = {"value": value}
        samples.append(row)
    return {
        "version": 2, "status": status,
        "eval": {
            "run_id": "private-run", "eval_id": "private-attempt",
            "packages": {"inspect_ai": "0.3.297"},
            "scorers": [{"name": "private-scorer", "score_name": "private-scorer"}],
        },
        "samples": samples,
        "results": {"total_samples": len(samples), "completed_samples": len(samples)},
    }


class CoverageNote(unittest.TestCase):
    def compare(self, left, right, expected=1):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            paths = [root / f"private-{name}.json" for name in ("before", "after", "plan")]
            for path, data in zip(paths, [left, right, PLAN]):
                path.write_text(json.dumps(data), encoding="utf-8")
            run = subprocess.run(
                [sys.executable, str(SCRIPT), *paths, "private-scorer"],
                env={**os.environ, "PYTHONPATH": str(ROOT / "src")},
                capture_output=True, text=True, check=False,
            )
        self.assertEqual(run.returncode, expected, run.stderr)
        self.assertNotIn("private", run.stdout + run.stderr)
        self.assertNotIn("sha256", run.stdout.lower())
        return run.stdout

    def assert_counts(self, note, both, before, after, neither):
        lines = [line for line in note.splitlines() if line.startswith("| Scored")]
        self.assertEqual(lines, [
            f"| Scored in both runs | {both} |",
            f"| Scored before only | {before} |",
            f"| Scored after only | {after} |",
            f"| Scored in neither | {neither} |",
        ])

    def test_equal_totals_can_hide_disjoint_scores(self):
        before = dump([0, 8, None, None])
        after = dump([None, None, 8, 0])
        after["samples"].reverse()
        self.assert_counts(self.compare(before, after), 0, 2, 2, 0)
        self.assert_counts(self.compare(before, before), 2, 0, 0, 2)

    def test_covered_does_not_mean_comparable_or_correct(self):
        numeric = dump([0, False, 4, 2])
        note = self.compare(numeric, numeric)
        self.assert_counts(note, 4, 0, 0, 0)
        self.assertIn("**incomplete**", note)
        self.assertIn("method suited to the scorer", note)
        note = self.compare(dump(["C"] * 4), dump(["I"] * 4), expected=0)
        self.assert_counts(note, 4, 0, 0, 0)
        self.assertIn("**complete**", note)

    def test_sample_error_excludes_score_and_absent_record_stays_in_plan(self):
        before = dump(["C", "C", "I"])
        before["samples"][0]["error"] = {"message": "private details"}
        self.assert_counts(self.compare(before, dump(["C", None, "C"])), 1, 1, 1, 1)

    def test_hold_suppresses_breakdown(self):
        note = self.compare(dump(["C"] * 4, "cancelled"), dump(["C"] * 4))
        self.assertIn("**held**", note)
        self.assertNotIn("|", note)

    def test_rejection_does_not_repeat_input(self):
        note = self.compare({"private": "invalid"}, dump(["C"] * 4), expected=2)
        self.assertIn("Input rejected", note)
        self.assertNotIn("|", note)
