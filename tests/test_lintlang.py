import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from hashlib import sha256
from pathlib import Path

from eval_coverage_check import audit
from eval_coverage_check.core import MAX_BYTES
from examples.lintlang.check import side

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "examples" / "lintlang" / "check.py"
PATHS = ["private/a.md", "private/b.md", "private/c.md"]


def encode(value):
    return json.dumps(value).encode()


def row(index=0, verdict="PASS", **extra):
    level = {"PASS": "low", "REVIEW": "medium", "FAIL": "critical"}.get(verdict)
    return {
        "file": PATHS[index],
        "verdict": verdict,
        "inspected": {"instructions": 1, "lines": 2},
        "not_inspected": [],
        "input_error": None,
        "skipped": None,
        "structural_findings": [{"severity": level, "evidence": "private excerpt"}] if level else [],
        "herm": {"score": 100},
        **extra,
    }


class ScanCoverage(unittest.TestCase):
    def invoke(self, before, after=None, *args, plan=PATHS, code=0):
        with tempfile.TemporaryDirectory() as tmp:
            files = []
            for name, data in (("plan", plan), ("before", before), ("after", after)):
                if data is not None:
                    path = Path(tmp) / f"{name}.json"
                    path.write_bytes(data if isinstance(data, bytes) else encode(data))
                    files.append(path)
            result = subprocess.run(
                [sys.executable, SCRIPT, *args, *files], check=False, capture_output=True, timeout=20
            )
        self.assertEqual(result.returncode, code, result.stderr)
        self.assertNotIn(b"private excerpt", result.stdout + result.stderr)
        if "--normalized" not in args:
            self.assertNotIn(b"private/", result.stdout + result.stderr)
        if code == 2:
            self.assertFalse(result.stdout)
            return
        self.assertFalse(result.stderr)
        return json.loads(result.stdout)

    def test_whole_receipt_matches_independent_schema_v1_input(self):
        report = [row(0), row(1, "REVIEW"), row(2, "FAIL")]
        expected = {
            "schema_version": 1,
            "run": {"id": sha256(encode(report)).hexdigest(), "attempt": "1",
                    "scorer": "LintLang review threshold"},
            "planned": [{"id": name, "epoch": 1} for name in PATHS],
            "records": [
                {"id": path, "epoch": 1, "error": False, "outcome": state}
                for path, state in zip(PATHS, ("pass", "fail", "fail"), strict=True)
            ],
        }
        run, receipt = side(encode(PATHS), encode(report))
        self.assertEqual(run, expected)
        reference = audit(expected)
        reference["summary"].update(roster_sha256=sha256(encode(PATHS)).hexdigest(),
                                    source_log_sha256=sha256(encode(report)).hexdigest())
        self.assertEqual(receipt, reference)
        self.assertEqual(self.invoke(report), reference["summary"])

    def test_equal_totals_move_a_failure_and_order_is_irrelevant(self):
        a = [row(0), row(1), row(2, "FAIL")]
        b = [row(2), row(1, "REVIEW"), row(0)]
        result = self.invoke(a, b, "--cases", "--fail-on-regression", code=3)
        self.assertEqual(result["status"], "complete")
        self.assertEqual([r["transition"] for r in result.pop("cases")], ["cc", "ci", "ic"])
        self.assertEqual(result, self.invoke(a, b))
        self.assertEqual(result["before"]["states"], result["after"]["states"])

    def test_missing_and_withheld_precede_regression_exit(self):
        a = [row(0), row(1), row(2, "FAIL")]
        b = [row(0, "REVIEW"), row(1, "SKIPPED", skipped="private excerpt", inspected={})]
        result = self.invoke(a, b, "--cases", "--fail-on-regression", code=1)
        self.assertEqual([r["transition"] for r in result["cases"]], ["ci", "withheld", "missing"])
        self.assertEqual(result["cases"][2]["position"], 3)
        self.assertEqual(result["ic"], 0)
        self.assertEqual(self.invoke([], code=1)["states"]["missing_record"], 3)

    def test_partial_filtered_and_error_evidence_is_never_a_pass(self):
        full = [row(0, baseline={"suppressed": 0}), row(1), row(2)]
        self.assertEqual(self.invoke(full)["status"], "complete")
        for uncertain in [
            row(not_inspected=["private excerpt"]), row(baseline={"suppressed": 2}),
            row(inspected={"lines": 2}), row(inspected={"instructions": 0}), row(inspected={}),
        ]:
            _, receipt = side(encode(PATHS), encode([uncertain, row(1), row(2)]))
            self.assertEqual(receipt["summary"]["states"]["explicit_unscored"], 1)
            self.assertEqual(receipt["summary"]["status"], "incomplete")
        # An empty file in a single-input scan can produce both a skip reason and an input error.
        error = row(0, "ERROR", input_error="private excerpt", skipped="empty", inspected={})
        self.assertEqual(self.invoke([error], code=1)["states"]["error_with_unscored"], 1)

    def test_duplicates_and_unplanned_paths_hold_all_present_pairs(self):
        a = [row(0), row(1), row(2)]
        b = [row(0), row(0), row(1), row(2, file=PATHS[2].upper())]
        pair = self.invoke(a, b, "--fail-on-regression", code=1)
        self.assertEqual(pair["status"], "held")
        self.assertEqual((pair["missing"], pair["withheld"]), (1, 2))
        self.assertEqual(pair["after"]["anomalies"], {
            "unknown_records": 1, "duplicate_identities": 1, "duplicate_extra_records": 1
        })
        self.assertEqual(pair["after"]["states"]["ambiguous_record"], 1)

    def test_invalid_inputs_emit_no_receipt(self):
        for plan in [[], ["private/a.md"] * 2, ["./private/a.md"], ["../a"], ["/a"], ["a\\b"]]:
            self.invoke([], plan=plan, code=2)
        for report in [
            [row(baseline={"suppressed": False})], [row(inspected={"instructions": True})],
            [row(0, "FAIL", structural_findings=[])], [row(0, "SKIPPED")],
            [row(structural_findings=[{}])], [{"fingerprint": "private excerpt"}],
            b'{"private excerpt":0}', b'[{"file":"private/a","file":"private/b"}]',
            b"[private excerpt]", b"[]" + b" " * MAX_BYTES,
        ]:
            self.invoke(report, code=2)

    @unittest.skipUnless(shutil.which("node"), "Node.js is needed for the differential test")
    def test_normalized_run_replays_in_python_and_node(self):
        report = [row(1, "FAIL"), row(0, baseline={"suppressed": 1})]
        run = self.invoke(report, None, "--normalized", code=1)
        summary = audit(run)["summary"]
        self.assertEqual((summary["states"]["fail"], summary["states"]["explicit_unscored"],
                          summary["states"]["missing_record"]), (1, 1, 1))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "run.json"
            path.write_bytes(encode(run))
            node = subprocess.run(
                ["node", ROOT / "browser/check-coverage.mjs", path], check=False, capture_output=True, timeout=20
            )
        self.assertEqual(node.returncode, 1, node.stderr)
        self.assertEqual(json.loads(node.stdout), {**summary, "source_sha256": sha256(encode(run)).hexdigest()})
