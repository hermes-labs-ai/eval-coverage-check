import unittest
from itertools import product

from eval_coverage_check import audit
from examples.partial_scores import comparison, fixture


class PartialScoreTests(unittest.TestCase):
    def test_retries_count_once_per_planned_trial(self):
        receipt = audit(fixture())["summary"]
        self.assertEqual(receipt["status"], "incomplete")
        self.assertEqual(receipt["states"]["error_without_score"], 3)
        self.assertEqual(
            comparison(fixture(), 18),
            dict(
                graded=17, passes=16, unresolved=3, planned=20,
                possible_passes=(16, 19), results=["loss", "loss", "tie", "win"],
            ),
        )

    def test_every_resolution_against_every_complete_baseline(self):
        for baseline in range(21):
            result = comparison(fixture(), baseline)
            for grades in product((False, True), repeat=3):
                resolved = fixture()
                for row, passed in zip(resolved["records"], grades):
                    row.update(error=False, outcome="pass" if passed else "fail")
                actual = audit(resolved)["summary"]
                self.assertEqual(actual["status"], "complete")
                passes = actual["states"]["pass"]
                expected = "tie" if passes == baseline else "win" if passes > baseline else "loss"
                self.assertEqual(result["results"][sum(grades)], expected)

    def test_refuse_held_or_nonbinary_scores(self):
        item = fixture()
        item["records"].append(item["records"][0])
        with self.assertRaisesRegex(ValueError, "held"):
            comparison(item, 18)
        item = fixture()
        item["records"][4]["outcome"] = "scored"
        with self.assertRaisesRegex(ValueError, "pass/fail"):
            comparison(item, 18)
        for invalid in (True, -1, 21, 17.5):
            with self.assertRaisesRegex(ValueError, "baseline"):
                comparison(fixture(), invalid)
