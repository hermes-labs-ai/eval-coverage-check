import io
import unittest
from contextlib import redirect_stdout

from examples.ifeval_replay import report


class ReplayTests(unittest.TestCase):
    def test_pair_by_id_even_when_totals_match_and_order_changes(self):
        output = io.StringIO()
        with redirect_stdout(output):
            report([1, 2, 3, 4], {1: 0, 2: 1, 3: None, 4: None}, {4: 1, 2: 0, 1: 1, 3: 0})
        self.assertEqual(output.getvalue().splitlines(), [
            "Cold (incomplete): 1/2 = 50.00%",
            "Restored (complete): 2/4 = 50.00%",
            "Changed grades among paired prompts: 2/2",
            "Passes among restored prompts: 1/2",
        ])

    def test_reject_missing_record_or_incomplete_reference(self):
        for cold, full in [({1: 1}, {1: 1, 2: 0}), ({1: 1, 2: None}, {1: 1, 2: None})]:
            with self.assertRaisesRegex(ValueError, "aligned records"):
                report([1, 2], cold, full)
