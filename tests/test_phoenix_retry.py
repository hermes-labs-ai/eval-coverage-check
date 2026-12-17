import json
import unittest
from types import SimpleNamespace

from eval_coverage_check import audit
from examples.phoenix_retry.replay import FIXTURE, PLAN, RETRY, normalize


def grade(key, score):
    return SimpleNamespace(experiment_run_id=key, name="exact", result={"score": score}, error=None)


def initial():
    return {
        "dataset_id": "routing", "dataset_version_id": "v1", "experiment_id": "DRY_RUN",
        "task_runs": [
            {"id": key, "dataset_example_id": case, "repetition_number": 1,
             "experiment_id": "DRY_RUN"}
            for key, case in zip("xyz", PLAN)
        ],
        "evaluation_runs": [
            grade("y", 0.0), grade("x", 1.0),
            SimpleNamespace(experiment_run_id="z", name="exact", result=None, error="timeout"),
        ],
    }


class PhoenixRetry(unittest.TestCase):
    def test_separate_receipts_and_out_of_order_grades(self):
        first, retry = json.loads(FIXTURE.read_text(encoding="utf-8"))
        self.assertEqual(first, normalize(initial(), PLAN, "initial"))
        self.assertEqual([row["state"] for row in audit(first)["details"]],
                         ["pass", "fail", "error_without_score", "missing_record"])
        self.assertEqual(retry["run"]["attempt"], "retry")
        self.assertEqual(retry["planned"], [{"id": "return", "epoch": 1}])
        self.assertEqual(audit(retry)["details"], [{"id": "return", "epoch": 1, "state": "pass"}])

    def test_missing_grade_retains_task(self):
        run = initial()
        run["evaluation_runs"].pop()
        report = audit(normalize(run, PLAN, "initial"))
        self.assertEqual(report["details"][2]["state"], "no_scorer_result")

    def test_reject_ambiguous_or_unrelated_rows(self):
        for change in (
            lambda r: r.update(dataset_version_id="v2"),
            lambda r: r["task_runs"][0].update(id="y"),
            lambda r: r["task_runs"][0].update(dataset_example_id="invoice"),
            lambda r: r["task_runs"][0].update(repetition_number=2),
            lambda r: r["task_runs"][0].update(error="failed"),
            lambda r: r["evaluation_runs"].append(grade("x", 0.0)),
            lambda r: r["evaluation_runs"].append(grade("other", 1.0)),
            lambda r: setattr(r["evaluation_runs"][0], "name", "another"),
            lambda r: setattr(r["evaluation_runs"][0], "error", "timeout"),
            lambda r: setattr(r["evaluation_runs"][0], "result", {"score": 0.5}),
        ):
            run = initial()
            change(run)
            with self.subTest(change=change), self.assertRaises(ValueError):
                normalize(run, PLAN, "initial")
        with self.assertRaises(ValueError):
            normalize(initial(), RETRY, "retry")
