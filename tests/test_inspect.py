"""Synthetic schema controls plus a real mock-model replay with the inspect extra."""

import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import warnings
from importlib.metadata import version
from importlib.util import find_spec
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from eval_coverage_check.core import InputError, parse_input
from eval_coverage_check.inspect import _VERSIONS, inspect_log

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

    def test_supported_producers(self):
        for release in ("0.3.295", "0.3.297", "0.3.298", "0.3.299"):
            with self.subTest(release=release):
                log = example()
                log["eval"]["packages"]["inspect_ai"] = release
                self.assertTrue(
                    summary(log)["adapter"].startswith(f"inspect-ai/{release} ")
                )

    def test_untested_producer_is_refused_with_a_next_step(self):
        for release in ("0.3.296", "0.3.300", "0.4.0", "0.3.299rc1", "0.3.300.dev1"):
            with self.subTest(release=release):
                log = example()
                log["eval"]["packages"]["inspect_ai"] = release
                with self.assertRaises(InputError) as raised:
                    summary(log)
                message = str(raised.exception)
                self.assertIn(f"comes from Inspect AI {release}. ", message)
                self.assertIn("0.3.295, 0.3.297, 0.3.298 or 0.3.299", message)
                self.assertIn("eval-coverage-check/releases", message)
                self.assertIn("run the evaluation again", message)

    def test_refusal_never_echoes_private_text(self):
        unknown = "an unknown Inspect AI version"
        for release, source in (
            ("0.3.299+private", "a local build of Inspect AI 0.3.299"),
            ("0.3.299+private\r", "a local build of Inspect AI 0.3.299"),
            ("0.3.300.dev1+private", "a local build of Inspect AI 0.3.300.dev1"),
            ("0.3.299private", unknown),
            ("0.3.299 private", unknown),
            ("private", unknown),
            ("0.3.299\n", unknown),
            ("0.3." + "9" * 99, unknown),
            (["0.3.299"], unknown),
            (None, unknown),
        ):
            with self.subTest(release=release):
                log = example()
                log["eval"]["packages"]["inspect_ai"] = release
                with self.assertRaises(InputError) as raised:
                    summary(log)
                self.assertTrue(
                    str(raised.exception).startswith(f"This log comes from {source}. ")
                )
                self.assertNotIn("private", str(raised.exception))
        with self.assertRaisesRegex(InputError, "This log has format 3"):
            summary({**example(), "version": 3})
        with self.assertRaisesRegex(InputError, "This log has format unknown"):
            summary({**example(), "version": "private"})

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
            (
                [
                    # The producer is named even when its samples are unreadable.
                    ("samples/a.json", b'{"id":true,"epoch":1}'),
                    (
                        "header.json",
                        b'{"version":2,"eval":{"packages":{"inspect_ai":"0.3.300"}}}',
                    ),
                ],
                "comes from Inspect AI 0.3.300",
            ),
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
            expected = {
                "complete": {"pass": 1, "fail": 1},
                "incomplete": {
                    "pass": 3,
                    "fail": 2,
                    "explicit_unscored": 2,
                    "no_scorer_result": 2,
                    "error_without_score": 1,
                    "missing_record": 2,
                },
            }
            for status, states in expected.items():
                directory = root / status
                roster = directory / "planned.json"
                plan = parse_input(roster.read_bytes())
                (archive,) = (directory / "logs").glob("*.eval")
                (written,) = (directory / "logs").glob("*.json")
                dump = directory / "dump.json"
                with dump.open("wb") as stream:
                    subprocess.run(
                        [sys.executable, "-m", "inspect_ai", "log", "dump", str(archive)],
                        check=True,
                        stdout=stream,
                        timeout=90,
                    )
                for path in (archive, written, dump):
                    with self.subTest(status=status, source=path.suffix, name=path.stem):
                        native = path.suffix == ".eval"
                        report = inspect_log(
                            path.read_bytes(), plan, "grade_answer", native=native
                        )["summary"]
                        self.assertIn(f"inspect-ai/{version('inspect-ai')} ", report["adapter"])
                        self.assertEqual(report["status"], status)
                        self.assertEqual(
                            {k: n for k, n in report["states"].items() if n}, states
                        )
                        if native or not shutil.which("node"):
                            continue
                        run = subprocess.run(
                            [
                                "node",
                                str(generator.with_name("check-inspect.mjs")),
                                str(path),
                                str(roster),
                                "grade_answer",
                            ],
                            check=False,
                            capture_output=True,
                            timeout=30,
                        )
                        self.assertEqual(run.returncode, int(status != "complete"))
                        browser = json.loads(run.stdout)
                        for key in ("status", "states", "native", "adapter"):
                            self.assertEqual(browser[key], report[key])

    def test_installed_release_is_supported(self):
        self.assertIn(version("inspect-ai"), _VERSIONS)

    def test_rescoring_never_mixes_two_passes(self):
        """Only the last case has a first grade (I). The second pass grades all C."""
        from inspect_ai import Task, score
        from inspect_ai import eval as evaluate
        from inspect_ai.dataset import Sample
        from inspect_ai.log import write_eval_log
        from inspect_ai.scorer import Score, accuracy, scorer

        second = False

        @scorer(metrics=[accuracy()])
        def grade():
            async def run(state, target):
                if second:
                    return Score(value="C")
                return Score(value="I") if state.sample_id == "c" else None

            return run

        plan = [{"id": case, "epoch": 1} for case in "abc"]
        named = tuple(map(int, version("inspect-ai").split("."))) >= (0, 3, 299)
        with tempfile.TemporaryDirectory() as tmp:
            # Inspect AI 0.3.299 added dicts of scorers to Task.
            for scorers in (grade, lambda: {"grade": grade()}) if named else (grade,):
                second = False
                task = Task(
                    dataset=[Sample(id=case, input="q", target="a") for case in "abc"],
                    scorer=scorers(),
                )
                (log,) = evaluate(
                    task, model="mockllm/model", log_dir=tmp, display="none"
                )
                second = True
                log = score(log, grade(), action="append", display="none")
                for suffix in (".eval", ".json"):
                    path = Path(tmp) / f"rescored{suffix}"
                    write_eval_log(log, str(path))

                    def states(key, path=path, suffix=suffix):
                        report = inspect_log(
                            path.read_bytes(), plan, key, native=suffix == ".eval"
                        )
                        return [row["state"] for row in report["details"]]

                    with self.subTest(scorers=scorers, suffix=suffix):
                        if scorers is grade:
                            for key in ("grade", "grade1"):
                                with self.assertRaisesRegex(InputError, "Repeated"):
                                    states(key)
                        else:
                            self.assertEqual(
                                states("grade"), ["no_scorer_result"] * 2 + ["fail"]
                            )
                            self.assertEqual(states("grade1"), ["pass"] * 3)
