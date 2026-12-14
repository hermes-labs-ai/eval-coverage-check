import json
import re
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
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
        rows = re.findall(r"^\| `([^`]+)` \|.*\| ([^|]+) \|$", GUIDE, re.MULTILINE)
        self.assertEqual([list(row) for row in rows], expected)


if __name__ == "__main__":
    unittest.main()
