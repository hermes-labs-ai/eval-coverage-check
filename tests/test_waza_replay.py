import json
import unittest
from pathlib import Path

from examples.waza.check import coverage


RESULT = json.loads(
    (Path(__file__).resolve().parents[1] / "examples/waza/result.json").read_bytes()
)
PAIRS = RESULT["pairs"]


class WazaReplayTests(unittest.TestCase):
    def test_typed_zero_loses_numeric_presence(self):
        for version in ("1.0", "1.4"):
            self.assertEqual(RESULT["compatibility"][version],
                             {"original": 1, "zero": 0, "omitted": 0, "null": 0})
        saved = PAIRS["zero"]["saved_validations"]
        self.assertEqual(saved["answer"]["score"], 0)
        for name in ("zero", "omitted", "null"):
            pair = PAIRS[name]
            self.assertEqual(pair["saved_validations"], saved)
            self.assertIs(pair["input"][1]["validations"]["answer"]["passed"], False)
            self.assertEqual(coverage(pair), (2 if name == "zero" else 1, 2, 0))

    def test_operational_statistics_and_numeric_coverage(self):
        for name in ("zero", "omitted", "null", "empty", "partial", "skipped", "scored_error"):
            pair = PAIRS[name]
            self.assertIs(pair["flaky"], True)
            self.assertEqual(pair["pass_rate"], 0.5)
            self.assertEqual(pair["avg_score"], 1 if name == "scored_error" else 0.5)
            self.assertEqual(pair["error_runs"], int(name in ("empty", "partial", "scored_error")))
        for name in ("empty", "partial", "skipped"):
            self.assertEqual(coverage(PAIRS[name]), (1, 2, 0))
        self.assertEqual(coverage(PAIRS["scored_error"]), (2, 2, 1))

    def test_plan_survives_missing_trial_and_rejects_duplicate(self):
        first = PAIRS["zero"]["input"][0]
        self.assertEqual(coverage({"input": [first]}), (1, 2, 0))
        with self.assertRaises(ValueError):
            coverage({"input": [first, first]})
