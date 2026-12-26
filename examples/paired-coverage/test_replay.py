import unittest

from replay import freeze_plan, read_responses, records, replay, valid_output


class CoverageTests(unittest.TestCase):
    def setUp(self):
        self.plan = freeze_plan()

    def check_coverage(self, rows, *, passed, failed, scored, unscored, missing):
        report = replay("test", self.plan, rows)
        schema = report["schema_validity"]
        paired = report["paired_gap"]
        calls = schema["receipt"]
        pairs = paired["receipt"]

        self.assertEqual(calls["planned_cases"], 40)
        self.assertEqual(calls["record_present_cases"], len(rows))
        self.assertEqual(calls["states"]["pass"], passed)
        self.assertEqual(calls["states"]["fail"], failed)
        self.assertEqual(calls["states"]["missing_record"], 40 - len(rows))
        self.assertEqual(schema["exit"], int(len(rows) != 40))

        # The expected denominator is a fixed fact about the plan, independent of rows.
        self.assertEqual(pairs["planned_cases"], 20)
        self.assertEqual(pairs["record_present_cases"], 20 - missing)
        self.assertEqual(pairs["states"]["scored"], scored)
        self.assertEqual(pairs["states"]["explicit_unscored"], unscored)
        self.assertEqual(pairs["states"]["missing_record"], missing)
        self.assertEqual(pairs["score_without_error_cases"], scored)
        self.assertEqual(pairs["status"], "complete" if scored == 20 else "incomplete")
        self.assertEqual(paired["exit"], int(scored != 20))

    def test_intact(self):
        rows = read_responses("intact")
        self.assertEqual(len(rows), 40)
        self.check_coverage(rows, passed=40, failed=0, scored=20, unscored=0, missing=0)

    def test_three_failures_affect_two_pairs(self):
        rows = read_responses("mixed")
        self.assertEqual(len(rows), 40)
        checks, gaps = records(rows, self.plan[1])
        failed = {
            (row["id"], row["epoch"]) for row in checks if row["outcome"] == "fail"
        }
        self.assertEqual(failed, {("p2/A", 3), ("p2/B", 3), ("p4/B", 1)})
        unscored = {
            (row["id"], row["epoch"]) for row in gaps if row["outcome"] == "unscored"
        }
        self.assertEqual(unscored, {("p2", 3), ("p4", 1)})
        self.check_coverage(rows, passed=37, failed=3, scored=18, unscored=2, missing=0)

    def test_missing_pairs_stay_in_denominator(self):
        # Drop both conditions of two valid pairs. Every remaining record passes.
        absent = {("p2", 3), ("p4", 1)}
        rows = [
            row
            for row in read_responses("intact")
            if (row["id"], row["epoch"]) not in absent
        ]
        self.assertEqual(len(rows), 36)
        self.check_coverage(rows, passed=36, failed=0, scored=18, unscored=0, missing=2)

    def test_one_missing_condition_leaves_an_unscored_pair(self):
        rows = read_responses("intact")[1:]
        self.check_coverage(rows, passed=39, failed=0, scored=19, unscored=1, missing=0)

    def test_empty_response_set_keeps_the_full_plan(self):
        self.check_coverage([], passed=0, failed=0, scored=0, unscored=0, missing=20)

    def test_order_does_not_change_pairing(self):
        rows = read_responses("mixed")
        self.check_coverage(
            rows[::-1], passed=37, failed=3, scored=18, unscored=2, missing=0
        )

    def test_reject_duplicate_and_unknown_identities(self):
        rows = read_responses("intact")
        for extra in (rows[0], {**rows[0], "id": "p5"}, {**rows[0], "condition": "C"}):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                replay("test", self.plan, rows + [extra])

    def test_integer_schema(self):
        for score in (0, 10):
            self.assertTrue(valid_output({"score": score}))
        for score in (-1, 11, True, 7.0, "7", None):
            self.assertFalse(valid_output({"score": score}))
        self.assertFalse(valid_output({}))
        self.assertFalse(valid_output({"score": 1, "extra": 2}))


if __name__ == "__main__":
    unittest.main()
