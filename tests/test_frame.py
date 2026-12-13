"""Data Explorer example using full synthetic Inspect JSON dumps."""

import json
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path


@unittest.skipUnless(find_spec("pandas"), "optional DataFrame example")
class FrameTests(unittest.TestCase):
    def compare(self, before, after):
        from examples.inspect_frame import comparison_frame

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            plan = [
                {"id": 1, "epoch": 1},
                {"id": "1", "epoch": 1},
                {"id": 1, "epoch": 2},
            ]
            (root / "plan.json").write_text(json.dumps(plan))
            for name, data in [("old", before), ("new", after)]:
                samples = [
                    {
                        **plan[index],
                        "input": "private transcript",
                        "scores": {"match": {"value": value}},
                    }
                    for index, value in data
                ]
                log = {
                    "version": 2,
                    "status": "success",
                    "eval": {
                        "run_id": name,
                        "eval_id": name,
                        "packages": {"inspect_ai": "0.3.297"},
                        "scorers": [{"name": "match", "score_name": "match"}],
                    },
                    "samples": samples,
                    "results": {
                        "total_samples": len(samples),
                        "completed_samples": len(samples),
                    },
                }
                (root / name).write_text(json.dumps(log))
            return comparison_frame(
                root / "old", root / "new", root / "plan.json", "match"
            )

    def test_reordered_mixed_ids_and_epochs(self):
        frame = self.compare(
            [(1, "I"), (0, "C"), (2, "C")], [(2, "C"), (1, "C"), (0, "I")]
        )
        self.assertEqual(frame.id.tolist(), [1, "1", 1])
        self.assertEqual(frame.id_type.tolist(), ["number", "text", "number"])
        self.assertEqual(frame.epoch.tolist(), [1, 1, 2])
        self.assertEqual(frame.delta.tolist(), [-1, 1, 0])
        self.assertEqual(frame[frame.delta < 0].transition.tolist(), ["ci"])
        self.assertNotIn("private transcript", frame.to_string())

    def test_missing_and_nonbinary_are_not_zero(self):
        frame = self.compare([(0, "I"), (1, 1), (2, "C")], [(0, "I"), (1, 0)])
        self.assertEqual(frame.transition.tolist(), ["ii", "withheld", "missing"])
        self.assertEqual(frame.delta.isna().tolist(), [False, True, True])
        self.assertEqual(frame.delta[0], 0)
        self.assertTrue((frame.status == "incomplete").all())

    def test_duplicate_holds_even_otherwise_comparable_rows(self):
        items = [(0, "I"), (1, "C"), (2, "I")]
        frame = self.compare(items, items + [(0, "I")])
        self.assertTrue((frame.status == "held").all())
        self.assertTrue(frame.delta.isna().all())
