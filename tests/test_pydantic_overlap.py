import unittest
from importlib.util import find_spec
from types import SimpleNamespace as Row

if find_spec("pydantic_evals"):
    from examples.pydantic_overlap import demo, paired_coverage


def case(name, value=None, *, failed=False):
    return Row(
        name=name,
        source_case_name=None,
        scores={} if value is None else {"judge": Row(value=value)},
        evaluator_failures=["private error"] if failed else [],
    )


def report(*cases):
    return Row(cases=cases, failures=[], report_evaluator_failures=[])


@unittest.skipUnless(find_spec("pydantic_evals"), "optional Pydantic Evals example")
class OverlapTests(unittest.TestCase):
    def test_native_timeout_replay(self):
        self.assertEqual(demo(), {
            "planned": 4, "before_scored": 3, "after_scored": 3,
            "paired": 2, "before_only": 1, "after_only": 1, "neither": 0,
            "before_mean": 1/3, "after_mean": 2/3,
            "paired_before_mean": 0.5, "paired_after_mean": 0.5,
            "paired_changed": 0,
        })

    def test_join_by_name_and_equal_means_can_hide_changes(self):
        a = report(case("x", 1), case("y", 0))
        b = report(case("y", 1), case("x", 0))
        result = paired_coverage(a, b, ["x", "y", "missing"], "judge")
        self.assertEqual(result["paired_changed"], 2)
        self.assertEqual(result["neither"], 1)
        self.assertEqual(result["paired_before_mean"], result["paired_after_mean"])

    def test_disjoint_scores_and_errors_do_not_look_like_stability(self):
        a = report(case("x", 0), case("y", 1, failed=True))
        b = report(case("x"), case("y", 1))
        result = paired_coverage(a, b, ["x", "y"], "judge")
        self.assertEqual(result["paired"], 0)
        self.assertEqual(result["before_only"], 1)
        self.assertEqual(result["after_only"], 1)
        for field in ("paired_changed", "paired_before_mean", "paired_after_mean"):
            self.assertIsNone(result[field])
        self.assertNotIn("private error", str(result))

    def test_reject_ambiguous_or_invalid_comparisons(self):
        repeated = case("x", 1)
        repeated.source_case_name = "x"
        task_failure, report_failure = report(), report()
        task_failure.failures.append("failed task")
        report_failure.report_evaluator_failures.append("failed evaluator")
        for bad in (
            report(case("x", 1), case("x", 0)),
            report(case("extra", 1)), report(repeated),
            report(case("x", float("nan"))), report(case("x", float("inf"))),
            report(case("x", True)), task_failure, report_failure,
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                paired_coverage(report(), bad, ["x"], "judge")
        for plan in ("x", ["x", "x"], [1], []):
            with self.subTest(plan=plan), self.assertRaises(ValueError):
                paired_coverage(report(), report(), plan, "judge")
