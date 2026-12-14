import unittest

from eval_coverage_check.core import compare
from examples.lm_eval_pair.replay import normalize


def sample(case, position, grade):
    return {
        "doc_id": position,
        "doc": case,
        "target": case["answer"],
        "arguments": {"gen_args_0": {"arg_0": case["question"]}},
        "filter": "none",
        "metrics": ["exact_match"],
        "exact_match": grade,
    }


class SamplePairTests(unittest.TestCase):
    def setUp(self):
        self.plan = [
            {"id": "a", "question": "first", "answer": "yes"},
            {"id": "b", "question": "second", "answer": "no"},
        ]
        a, b = self.plan
        self.left = normalize(self.plan, [sample(a, 0, 1), sample(b, 1, 0)], "before")
        self.reverse = [sample(b, 0, 0), sample(a, 1, 1)]

    def compare_rows(self, rows):
        return compare(self.left, normalize(self.plan, rows, "after"))["summary"]

    def test_reordering_preserves_real_changes(self):
        rows = self.reverse
        self.assertEqual(self.compare_rows(rows)["cc"], 1)
        rows[1]["exact_match"] = 0.0
        self.assertEqual(self.compare_rows(rows)["ci"], 1)

    def test_missing_and_duplicate_rows(self):
        self.assertEqual(self.compare_rows(self.reverse[:1])["missing"], 1)
        self.assertEqual(self.compare_rows(self.reverse * 2)["status"], "held")

    def test_reject_drift_and_invalid_scores(self):
        for change in (
            {"doc": dict(self.plan[1], id="unknown")},
            {"doc": dict(self.plan[1], question="changed")},
            {"arguments": {"gen_args_0": {"arg_0": "other"}}},
            {"target": "yes"},
            {"filter": "other"},
            {"metrics": ["other"]},
            {"exact_match": False},
            {"exact_match": 0.5},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.compare_rows([dict(self.reverse[0], **change)])
