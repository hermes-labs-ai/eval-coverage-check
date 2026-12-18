"""Keep copyable Action examples on the revision exercised by classroom CI."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ACTION = "hermes-labs-ai/eval-coverage-check-action"


class ActionExamples(unittest.TestCase):
    def test_copyable_pins_match_classroom(self):
        workflow = (ROOT / ".github/workflows/classroom.yml").read_text(encoding="utf-8")
        pin = re.search(rf"(?m)^\s*uses: {ACTION}@([a-f0-9]{{40}})\s*$", workflow)
        self.assertIsNotNone(pin)
        revision = pin[1]
        for path in ("README.md", "examples/classroom/README.md", ".github/workflows/classroom.yml"):
            with self.subTest(path=path):
                text = (ROOT / path).read_text(encoding="utf-8")
                refs = re.findall(rf"{ACTION}(?:/replay)?@([\w.-]+)", text)
                self.assertTrue(refs)
                self.assertEqual(set(refs), {revision})
