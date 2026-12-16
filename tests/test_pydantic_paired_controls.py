import unittest
from importlib.util import find_spec
from types import SimpleNamespace

from examples.paired_controls import (
    CONTROLS,
    inspect_report,
    possible_directions,
    pydantic_report,
    read_report,
    replay_controls,
)


class ComparisonControls(unittest.TestCase):
    def test_all_completion_signs_are_possible(self):
        for rows in CONTROLS.values():
            self.assertEqual(
                possible_directions(*rows), {"worse": 1, "tied": 4, "better": 11}
            )

    def test_duplicate_cannot_replace_a_missing_case(self):
        def duplicate(row):
            scored = [
                (k, SimpleNamespace(value=int(v)), False) for k, v in zip("ABCD", row)
            ]
            return 0.25, scored + [("E", None, True)] * 2

        with self.assertRaisesRegex(ValueError, "Unexpected case states"):
            read_report(duplicate, "1000--")

    def check_framework(self, run):
        results = replay_controls(run)
        for label, change in (("loss", -0.5), ("gain", 0.5)):
            self.assertEqual(
                results[label],
                {
                    "reported_means": [0.25, 0.5],
                    "scored": [4, 4],
                    "paired": 2,
                    "paired_change": change,
                    "withheld": 4,
                },
            )

    @unittest.skipUnless(find_spec("pydantic_evals"), "optional Pydantic Evals replay")
    def test_pydantic(self):
        self.check_framework(pydantic_report)

    @unittest.skipUnless(find_spec("inspect_ai"), "optional Inspect replay")
    def test_inspect(self):
        self.check_framework(inspect_report)
