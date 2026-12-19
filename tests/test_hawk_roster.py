import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from eval_coverage_check import InputError
from examples.hawk_roster import check

TARGET = {"eval_set_id": "private-set", "eval_id": "private-eval", "filename": "private.eval"}
PLAN = {**TARGET, "planned": [
    {"id": str(i), "epoch": j} for i in range(17) for j in (1, 2, 3)
]}
ROWS = [
    {**TARGET, **key, "is_provisional": False, "is_invalid": False,
     "scores": [], "error_message": "private content"} for key in PLAN["planned"]
]


class HawkRoster(unittest.TestCase):
    def test_listing_only(self):
        for rows, once, missing, duplicates, unknown in [
            (ROWS[:50], 50, 1, 0, 0),
            (ROWS[::-1], 51, 0, 0, 0),
            (ROWS[:-1] + ROWS[:1], 49, 1, 1, 0),
            (ROWS + [{**ROWS[0], "epoch": 4}], 51, 0, 0, 1),
            ([], 0, 51, 0, 0),
        ]:
            with self.subTest(once=once, missing=missing, unknown=unknown):
                self.assertEqual(check.compare(PLAN, rows), {
                    "planned": 51, "listed_rows": len(rows), "listed_once": once,
                    "absent_from_listing": missing, "duplicate_keys": duplicates,
                    "unexpected_rows": unknown,
                    "roster_matches_listing": not (missing or duplicates or unknown),
                })

    def test_refuse_mixed_or_uncertain_evidence(self):
        for field in (*TARGET, "is_provisional", "is_invalid", "id", "epoch"):
            for value in (None, True, 1 if field == "id" else ""):
                with self.subTest(field=field, value=value), self.assertRaises(InputError):
                    check.compare(PLAN, [{**ROWS[0], field: value}])
        for roster in (ROWS, PLAN["planned"] * 2, [{"id": 1, "epoch": 1}], []):
            with self.assertRaises(InputError):
                check.compare({**PLAN, "planned": roster}, ROWS)

    def test_local_files_exit_codes_and_counts_only(self):
        with TemporaryDirectory() as temp:
            plan = Path(temp) / "plan.json"
            samples = Path(temp) / "samples.json"
            plan.write_text(json.dumps(PLAN))
            for data, code in [(json.dumps(ROWS), 0), (json.dumps(ROWS[:50]), 1),
                               ('[{"id":"private","id":"other"}]', 2),
                               (" " * (2 * 1024 * 1024) + "[]", 2)]:
                samples.write_text(data)
                result = subprocess.run(
                    [sys.executable, check.__file__, plan, samples],
                    text=True, capture_output=True,
                )
                self.assertEqual(result.returncode, code)
                self.assertNotIn("private", result.stdout + result.stderr)
                if code == 2:
                    self.assertEqual(result.stdout, "")
                else:
                    self.assertIs(json.loads(result.stdout)["roster_matches_listing"], code == 0)
