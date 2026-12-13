import unittest
from importlib.util import find_spec
from types import SimpleNamespace as Row

if find_spec("pydantic_evals"):
    from examples.pydantic_groups import by_language, demo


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
