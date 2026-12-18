import json
import subprocess
import sys
import unittest
from pathlib import Path

from eval_coverage_check import check

ROOT = Path(__file__).resolve().parents[1]


class ReleaseTests(unittest.TestCase):
    def test_documented_receipt(self):
        source = ROOT / "examples/run.json"
        expected = json.loads((ROOT / "examples/receipt.json").read_bytes())
        self.assertEqual(check(source)["summary"], expected)
        run = subprocess.run(
            [sys.executable, "-m", "eval_coverage_check", "audit", str(source)],
            capture_output=True,
            check=False,
        )
        self.assertEqual(run.returncode, 1)
        self.assertEqual(json.loads(run.stdout), expected)
        self.assertFalse(run.stderr)

    def test_visible_controls_wait_for_module_startup(self):
        from html.parser import HTMLParser

        disabled = set()

        class Controls(HTMLParser):
            def handle_starttag(self, tag, attrs):
                attrs = dict(attrs)
                if tag in ("button", "input") and "disabled" in attrs:
                    disabled.add(attrs.get("id"))

        controls = Controls()
        controls.feed((ROOT / "browser/index.html").read_text(encoding="utf-8"))
        for name in ("example", "compare", "paired", "log-file", "after-file",
                     "roster-file", "scorer", "check", "clear"):
            self.assertIn(name, disabled)

    def test_bundle_matches_browser(self):
        from zipfile import ZipFile

        folder = ROOT / "browser"
        with ZipFile(folder / "eval-coverage-check.zip") as bundle:
            for path in folder.iterdir():
                if (
                    path.is_file()
                    and path.suffix != ".zip"
                    and not path.name.startswith(".")
                ):
                    self.assertEqual(
                        bundle.read("eval-coverage-check/" + path.name),
                        path.read_bytes(),
                    )
