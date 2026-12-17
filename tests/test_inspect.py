"""Synthetic schema controls plus a real mock-model replay with the inspect extra."""

import io
import json
import subprocess
import sys
import tempfile
import unittest
import warnings
from importlib.util import find_spec
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from eval_coverage_check.core import InputError, parse_input
from eval_coverage_check.inspect import inspect_log

PLAN = [{"id": "private case", "epoch": 1}]


def example(value="C"):
    return {
        "version": 2,
        "status": "success",
        "eval": {
            "run_id": "private run",
            "eval_id": "private attempt",
            "packages": {"inspect_ai": "0.3.295"},
            "scorers": [{"name": "private name", "score_name": "grade"}],
        },
        "samples": [{**PLAN[0], "scores": {"grade": {"value": value}}}],
        "results": {"total_samples": 1, "completed_samples": 1},
    }


def summary(log, scorer="grade"):
    return inspect_log(json.dumps(log).encode(), PLAN, scorer)["summary"]


class InspectDumpTests(unittest.TestCase):
    def test_supplied_values_and_errors(self):
        for value, state in [
            ("C", "pass"),
            ("I", "fail"),
            (0, "scored"),
            (8, "scored"),
            (False, "scored"),
            ("NaN", "scored"),
            ([], "scored"),
            ({}, "scored"),
            (float("nan"), "explicit_unscored"),
        ]:
            with self.subTest(value=value):
                log = example(value)
                report = summary(log)
                self.assertEqual(report["states"][state], 1)
                self.assertEqual(
                    report["status"],
                    "incomplete" if state == "explicit_unscored" else "complete",
                )
                log["samples"][0]["error"] = {"message": "private message"}
                report = summary(log)
                self.assertEqual(report["status"], "incomplete")
                self.assertNotIn("private", json.dumps(report))

    def test_absence_and_native_counts(self):
        log = example()
        log["samples"][0]["scores"] = None
        self.assertEqual(summary(log)["states"]["no_scorer_result"], 1)
        log["samples"] = []
        with self.assertRaises(InputError):
            summary(log)
        log["results"] = None
        log["total_samples"] = 1
        report = summary(log)
        self.assertEqual(report["states"]["missing_record"], 1)
        self.assertEqual(
            report["native"],
            {"status": "success", "total_samples": 1, "completed_samples": None},
        )

    def test_held(self):
        for status in ("started", "cancelled", "error"):
            self.assertEqual(summary(dict(example(), status=status))["status"], "held")
        log = example()
        log["samples"] *= 2
        self.assertEqual(summary(log)["status"], "held")

    def test_invalid_evidence(self):
        for value in [None, float("inf"), float("-inf"), 10**320]:
            with self.assertRaises(InputError):
                summary(example(value))
        for change in [
            {"samples": None},
            {"invalidated": True},
            {"version": 3},
            {"status": "unknown"},
            {"results": {"completed_samples": True}},
            {"results": {"total_samples": -1}},
            {"results": {"total_samples": 2**53}},
        ]:
            with self.assertRaises(InputError):
                summary({**example(), **change})
        for change in [{"error": False}, {"scores": []}, {"invalidation": {}}]:
            log = example()
            log["samples"][0].update(change)
            with self.assertRaises(InputError):
                summary(log)
        with self.assertRaises(InputError):
            summary(example(), "absent")
        log = example()
        log["eval"]["scorers"][0]["score_name"] = []
        with self.assertRaises(InputError):
            summary(log)
        log = example()
        log["eval"]["packages"]["inspect_ai"] = "0.3.296"
        with self.assertRaises(InputError):
            summary(log)

    def test_malformed_archive(self):
        with self.assertRaises(InputError) as raised:
            inspect_log(b"private", PLAN, "grade", native=True)
        self.assertNotIn("private", str(raised.exception))


@unittest.skipUnless(
    find_spec("inspect_ai"), "install the inspect extra for native tests"
)
class NativeInspectTests(unittest.TestCase):
    def test_archive_guards(self):
        for entries, message in [
            ([("header.json", b'{"version":"2"}')], "format version"),
            ([("header.json", b"{}")], "format version"),
            ([("header.json", b'{"version":2,"invalidated":true}')], "Invalidated"),
            ([("_journal/start.json", b"{}")], "finalized"),
            ([("x", b""), ("x", b"")], "Duplicate archive"),
            ([("x.json", b'{"a":1,"a":2}')], "Duplicate JSON"),
            ([("samples/a.json", b'{"id":true,"epoch":1}')], "sample identity"),
            ([("x", b" " * (20 * 1024 * 1024 + 1))], "20 MiB"),
        ]:
            stream = io.BytesIO()
            with (
                ZipFile(stream, "w", compression=ZIP_DEFLATED) as archive,
                warnings.catch_warnings(),
            ):
                warnings.simplefilter("ignore", UserWarning)
                for name, data in entries:
                    archive.writestr(name, data)
            with self.assertRaisesRegex(InputError, message):
                inspect_log(stream.getvalue(), PLAN, "grade", native=True)

    def test_order_replay_separates_missing_evidence_from_missing_order(self):
        script = Path(__file__).resolve().parents[1] / "examples" / "inspect_orders.py"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "orders"
            subprocess.run(
                [sys.executable, str(script), str(root)],
                cwd=tmp,
                check=True,
                stdout=subprocess.DEVNULL,
                timeout=90,
            )
            plan = parse_input((root / "planned.json").read_bytes())
            self.assertEqual(plan, [{"id": f"M0{i}", "epoch": 1} for i in range(1, 7)])
            data = (root / "orders.eval").read_bytes()
            replies = inspect_log(data, plan, "match", native=True)
            orders = inspect_log(data, plan, "fulfilment", native=True)
            self.assertEqual(replies["summary"]["states"]["pass"], 6)
            self.assertEqual(orders["summary"]["status"], "incomplete")
            self.assertEqual(orders["summary"]["score_without_error_cases"], 5)
            self.assertEqual(
                [row["state"] for row in orders["details"]],
                ["pass", "fail", "fail", "pass", "no_scorer_result", "fail"],
            )

    def test_right_count_wrong_member(self):
        import asyncio
        from types import SimpleNamespace

        from examples.inspect_orders import fulfilment

        state = SimpleNamespace(
            sample_id="M01",
            metadata={"expected_new": 1, "new_orders": {"R51": "M99"}},
        )
        score = asyncio.run(fulfilment()(state, None))
        self.assertEqual(score.value, "I")

    def test_mock_model_replay(self):
        generator = (
            Path(__file__).resolve().parents[1] / "browser" / "make-native-fixture.py"
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "fixtures"
            subprocess.run(
                [sys.executable, str(generator), str(root)],
                cwd=tmp,
                check=True,
                stdout=subprocess.DEVNULL,
                timeout=90,
            )
            for status in ("complete", "incomplete"):
                directory = root / status
                plan = parse_input((directory / "planned.json").read_bytes())
                (path,) = (directory / "logs").glob("*.eval")
                result = inspect_log(
                    path.read_bytes(), plan, "grade_answer", native=True
                )
                report = result["summary"]
                self.assertEqual(report["status"], status)
                self.assertEqual(report["states"]["pass"], 1)
                if status == "complete":
                    self.assertEqual(report["states"]["fail"], 1)
                else:
                    for state in (
                        "explicit_unscored",
                        "no_scorer_result",
                        "missing_record",
                        "error_without_score",
                    ):
                        self.assertEqual(report["states"][state], 1)
