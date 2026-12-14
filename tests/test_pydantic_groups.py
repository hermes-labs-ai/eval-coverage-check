import json
import subprocess
import sys
import unittest
from pathlib import Path
from importlib.util import find_spec
from types import SimpleNamespace as Row

if find_spec("pydantic_evals"):
    from examples.pydantic_groups import (
        by_language, compare_assertion, demo, required_assertion, required_demo,
    )


def case(name, value=True, lang="en", error=False):
    return Row(
        name=name, source_case_name=None, metadata={"language": lang},
        assertions={} if value is None else {"match": Row(value=value)},
        evaluator_failures=["private"] if error else [],
    )


def report(*cases, crashes=()):
    return Row(cases=cases, failures=crashes, report_evaluator_failures=[])


@unittest.skipUnless(find_spec("pydantic_evals"), "optional Pydantic Evals example")
class LanguageTests(unittest.TestCase):
    def test_native_task_failures(self):
        result = demo()
        self.assertEqual(result["languages"]["es"], {
            "planned": 3, "passed": 1, "failed_assertion": 0,
            "task_errors": 2, "evaluator_errors": 0, "absent_assertion": 0,
            "missing_case": 0, "observed_pass_rate": 1,
            "confirmed_per_planned": 1/3, "below_minimum": False,
        })
        self.assertEqual(result["languages"]["en"]["confirmed_per_planned"], 1)
        self.assertEqual(result["pooled"]["observed_pass_rate"], 1)
        self.assertEqual(result["pooled"]["confirmed_per_planned"], 5/7)
        self.assertAlmostEqual(result["equal_language_confirmed_rate"], 2/3)
        self.assertAlmostEqual(result["confirmed_rate_gap"], 2/3)

    def test_distinguish_missing_results_from_false_and_withhold_small_group_gap(self):
        plan = [(n, "en") for n in "abcd"] + [("e", "es")]
        run = report(case("d", False), case("a"), case("b", None), case("c", error=True))
        result = by_language(run, plan, "match")
        en, es = (result["languages"][k] for k in ("en", "es"))
        self.assertEqual(en["failed_assertion"], 1)
        self.assertEqual(en["absent_assertion"], 1)
        self.assertEqual(en["evaluator_errors"], 1)
        self.assertEqual(en["observed_pass_rate"], 0.5)
        self.assertEqual(en["confirmed_per_planned"], 0.25)
        self.assertIsNone(es["observed_pass_rate"])
        self.assertEqual(es["missing_case"], 1)
        self.assertTrue(es["below_minimum"])
        self.assertIsNone(result["confirmed_rate_gap"])
        self.assertEqual(by_language(run, plan, "match", minimum=1)["confirmed_rate_gap"], 0.25)
        self.assertNotIn("private", str(result))

    def test_reject_ambiguous_inputs(self):
        repeated = case("a")
        repeated.source_case_name = "a"
        failed = report()
        failed.report_evaluator_failures = ["failed"]
        plan = [("a", "en")]
        for bad in (
            report(case("a"), crashes=[case("a")]), report(case("unknown")),
            report(case("a", 1)), report(repeated), failed,
            report(case("a", lang="es")), report(crashes=[case("a", lang="es")]),
        ):
            with self.subTest(run=bad), self.assertRaises(ValueError):
                by_language(bad, plan, "match")
        for bad in ([], plan * 2, ["ab"], [("a", "")]):
            with self.subTest(plan=bad), self.assertRaises(ValueError):
                by_language(report(), bad, "match")
        for minimum in (0, True, 1.5):
            with self.assertRaises(ValueError):
                by_language(report(), plan, "match", minimum=minimum)


@unittest.skipUnless(find_spec("pydantic_evals"), "optional Pydantic Evals example")
class RequiredTests(unittest.TestCase):
    def test_native_denominators(self):
        for mode, passes, observed, essential, fails, absent, rate, met in [
            ("pass", 100, 100, 20, 0, 0, 1.0, True),
            ("fail", 96, 100, 16, 4, 0, 0.8, False),
            ("omit", 96, 96, 16, 0, 4, 1.0, False),
            ("omit-all", 80, 80, 0, 0, 20, None, False),
        ]:
            with self.subTest(mode=mode):
                self.assertEqual(required_demo(mode), {
                    "all_assertions": {"passed": passes, "observed": observed},
                    "essential": {
                        "planned": 20, "passed": essential, "failed_assertion": fails,
                        "task_errors": 0, "evaluator_errors": 0, "missing_case": 0,
                        "absent_assertion": absent, "observed_pass_rate": rate,
                        "confirmed_per_planned": essential / 20, "met": met,
                    },
                })

    def test_errors_and_missing_cases_are_unconfirmed(self):
        run = report(case("a", error=True), case("b", None), crashes=[case("c")])
        result = required_assertion(run, ["a", "b", "c", "d"], "match")
        self.assertEqual(result, {
            "planned": 4, "passed": 0, "failed_assertion": 0,
            "task_errors": 1, "evaluator_errors": 1, "missing_case": 1,
            "absent_assertion": 1, "observed_pass_rate": None,
            "confirmed_per_planned": 0, "met": False,
        })
        self.assertNotIn("private", str(result))

    def test_bad_plans_and_ambiguous_runs_raise(self):
        repeated = case("a")
        repeated.source_case_name = "a"
        for plan in ([], ["a", "a"], "a", [" "], [None]):
            with self.subTest(plan=plan), self.assertRaises(ValueError):
                required_assertion(report(case("a")), plan, "match")
        for run in (report(case("a", 1)), report(repeated), report(case("extra")),
                    report(case("a"), crashes=[case("a")])):
            with self.subTest(run=run), self.assertRaises(ValueError):
                required_assertion(run, ["a"], "match")

    def test_example_status_is_separate_from_the_base_cli(self):
        script = Path(__file__).resolve().parents[1] / "examples" / "pydantic_groups.py"
        for mode, code in (("pass", 0), ("fail", 1), ("omit", 1), ("omit-all", 1)):
            with self.subTest(mode=mode):
                run = subprocess.run([sys.executable, str(script), "--required", mode],
                                     capture_output=True, text=True, timeout=60)
                self.assertEqual(run.returncode, code, run.stderr)
                self.assertEqual(json.loads(run.stdout), required_demo(mode))


@unittest.skipUnless(find_spec("pydantic_evals"), "optional Pydantic Evals example")
class ComparisonTests(unittest.TestCase):
    def test_case_and_assertion_order_do_not_define_identity(self):
        a = case("a")
        b = case("b", False)
        a.assertions = {"other": Row(value=False), "match": Row(value=True)}
        b.assertions["other"] = Row(value=True)
        before = report(b, a)
        after = report(case("a", False), case("b"))
        plan = ["a", "b"]
        self.assertEqual(required_assertion(before, plan, "match"),
                         required_assertion(after, plan, "match"))
        self.assertEqual(compare_assertion(before, after, plan, "match"), [
            {"case": "a", "assertion": "match", "before": "pass", "after": "fail", "changed": True},
            {"case": "b", "assertion": "match", "before": "fail", "after": "pass", "changed": True},
        ])
        for row in compare_assertion(before, report(a, b), plan, "match"):
            self.assertIs(row["changed"], False)

    def test_unpaired_results_are_neither_changes_nor_matches(self):
        plan = list("abcde")
        before = report(*(case(name) for name in plan))
        after = report(case("a", None), case("b", error=True), crashes=[case("c")])
        rows = compare_assertion(before, after, plan, "match")
        self.assertEqual([row["after"] for row in rows], [
            "no_scorer_result", "error_with_score", "task_error", "missing_record", "missing_record",
        ])
        self.assertTrue(all(row["changed"] is None for row in rows))
        self.assertIsNone(compare_assertion(after, after, plan, "match")[0]["changed"])
        for bad in (report(case("f")), report(case("a"), case("a")), report(case("a", 1))):
            with self.subTest(run=bad), self.assertRaises(ValueError):
                compare_assertion(before, bad, plan, "match")

    def test_reordered_native_diff_and_named_controls(self):
        script = Path(__file__).resolve().parents[1] / "examples" / "pydantic_groups.py"
        run = subprocess.run([sys.executable, str(script), "--compare"],
                             capture_output=True, text=True, timeout=60, check=True)
        control, swapped = run.stdout.split("Order and answers")
        self.assertIn("By name: 0 changed, 0 unresolved", control)
        self.assertIn("By name: 4 changed, 0 unresolved", swapped)
        self.assertEqual(swapped.count("pass -> fail"), 2)
        self.assertEqual(swapped.count("fail -> pass"), 2)
        for text in (control, swapped):
            self.assertIn("50.0%", text)
        self.assertEqual(control.count("→"), 2)
        self.assertNotIn("→", swapped)
