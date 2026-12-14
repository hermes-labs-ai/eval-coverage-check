import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLASSROOM = ROOT / "examples/classroom"
GUIDE = (ROOT / "examples/classroom/README.md").read_text(encoding="utf-8")
OUTCOMES = {
    "cc": "Both correct",
    "ci": "Regressed",
    "ic": "Improved",
    "ii": "Both incorrect",
    "withheld": "Withheld",
    "missing": "Missing record",
}


def node(*args):
    return subprocess.run(
        ["node", *args], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout


@unittest.skipUnless(shutil.which("node"), "The class exercise uses Node.js")
class ClassroomTests(unittest.TestCase):
    def test_roster_output_matches_guide(self):
        self.assertIn(f"```text\n{node('examples/classroom/roster.mjs')}```", GUIDE)

    def test_answer_key_matches_browser_example(self):
        script = """
            import { compareNativeTexts, pairExample } from "./browser/pair.mjs";
            const e = pairExample();
            const r = compareNativeTexts(e.beforeText, e.afterText, e.rosterText, e.scorer);
            console.log(JSON.stringify(r.details.map(d => [d.id, d.transition])));
        """
        details = json.loads(node("--input-type=module", "--eval", script))
        expected = [[case, OUTCOMES[kind]] for case, kind in details]
        key = GUIDE.split("## Expected results", 1)[1].split("\n## ", 1)[0]
        rows = re.findall(r"^\| `([^`]+)` \|.*\| ([^|]+) \|$", key, re.MULTILINE)
        self.assertEqual([list(row) for row in rows], expected)

    def test_evidence_output_matches_guide(self):
        self.assertIn(f"```text\n{node('examples/classroom/evidence.mjs')}```", GUIDE)

    def test_scored_failure_crash_and_absent_case_stay_separate(self):
        run, plan = CLASSROOM / "run.json", CLASSROOM / "planned.json"
        logged = {sample["id"] for sample in json.loads(run.read_text())["samples"]}
        planned = {row["id"] for row in json.loads(plan.read_text())}
        # The roster is fixed apart from the log, so it can name a case with no record.
        self.assertEqual(planned - logged, {"not-in-log"})
        receipts = []
        for command in (
            ["node", "browser/check-inspect.mjs"],
            [sys.executable, "-m", "eval_coverage_check", "inspect"],
        ):
            result = subprocess.run(
                [*command, str(run), str(plan), "answer"],
                cwd=ROOT,
                capture_output=True,
                text=True,
            )
            self.assertEqual(result.returncode, 1, result.stderr)
            for private in (*planned, "Synthetic crash"):
                self.assertNotIn(private, result.stdout)
            receipts.append(json.loads(result.stdout))
        for receipt in receipts:
            self.assertEqual(receipt["status"], "incomplete")
            self.assertEqual(
                {state: n for state, n in receipt["states"].items() if n},
                {"fail": 1, "error_without_score": 1, "missing_record": 1},
            )
            self.assertEqual(
                (receipt["record_present_cases"], receipt["score_without_error_cases"]),
                (2, 1),
            )
            self.assertEqual(
                receipt["native"],
                {"status": "success", "total_samples": 2, "completed_samples": 1},
            )
        self.assertEqual(receipts[0]["states"], receipts[1]["states"])


if __name__ == "__main__":
    unittest.main()
