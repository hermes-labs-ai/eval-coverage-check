import unittest
from contextlib import closing

from qdrant_client import QdrantClient, models

from replay import COLLECTION, PLAN, replay, seed


class RetrievalCoverageTest(unittest.TestCase):
    def setUp(self):
        self.result = replay()

    def test_qdrant_filter_and_threshold_both_affect_the_empty_result(self):
        query = next(case for case in PLAN if case.id == "export-history")
        query_filter = models.Filter(
            must=[
                models.FieldCondition(
                    key="scope", match=models.MatchValue(value=query.scope)
                )
            ]
        )
        with closing(QdrantClient(":memory:")) as client:
            seed(client)
            for scope_filter, threshold, expected in (
                (query_filter, 0.50, [202]),
                (query_filter, 0.75, []),
                (None, 0.75, [303, 404]),
            ):
                with self.subTest(threshold=threshold, scoped=scope_filter is not None):
                    result = client.query_points(
                        collection_name=COLLECTION,
                        query=list(query.vector),
                        query_filter=scope_filter,
                        score_threshold=threshold,
                        limit=2,
                    )
                    self.assertEqual(
                        sorted(point.id for point in result.points), expected
                    )

    def test_candidate_keeps_request_ids_and_distinguishes_observed_states(self):
        run = self.result["runs"]["candidate"]
        expected_ids = [
            "reset-password",
            "export-history",
            "download-invoice",
            "change-billing-address",
            "recover-account",
        ]
        self.assertEqual([item["id"] for item in self.result["plan"]], expected_ids)
        observations = {row["id"]: row for row in run["observations"]}
        self.assertEqual(list(observations), expected_ids[:3] + expected_ids[4:])
        self.assertEqual(set(observations["recover-account"]), {"id", "error"})
        self.assertIn(
            "support_articles_unavailable", observations["recover-account"]["error"]
        )
        self.assertEqual(observations["export-history"]["points"], [])
        self.assertEqual(
            observations["reset-password"]["points"], [{"id": 101, "similarity": 1.0}]
        )
        self.assertEqual(
            observations["download-invoice"]["points"], [{"id": 303, "similarity": 1.0}]
        )
        self.assertEqual(
            [row["id"] for row in run["coverage_input"]["records"]], list(observations)
        )
        self.assertEqual(
            [row["state"] for row in run["coverage"]["details"]],
            ["pass", "fail", "pass", "missing_record", "error_without_score"],
        )
        summary = run["coverage"]["summary"]
        self.assertEqual(summary["record_present_cases"], 4)
        self.assertEqual(summary["score_without_error_cases"], 3)

    def test_restoring_execution_exposes_the_full_comparison(self):
        comparisons = self.result["comparisons"]
        keys = ("status", "cc", "ci", "ic", "ii", "missing", "withheld")
        self.assertEqual(
            tuple(comparisons["baseline_to_candidate"]["summary"][key] for key in keys),
            ("incomplete", 2, 1, 0, 0, 1, 1),
        )
        self.assertEqual(
            tuple(comparisons["baseline_to_restored"]["summary"][key] for key in keys),
            ("complete", 4, 1, 0, 0, 0, 0),
        )
        runs = self.result["runs"]
        for name in ("baseline", "restored"):
            with self.subTest(run=name):
                run = runs[name]
                self.assertEqual(
                    [row["id"] for row in run["observations"]],
                    [case.id for case in PLAN],
                )
                self.assertEqual(
                    run["coverage"]["summary"]["score_without_error_cases"], 5
                )
        self.assertEqual(
            runs["candidate"]["score_threshold"], runs["restored"]["score_threshold"]
        )
        self.assertEqual(
            [
                x["id"]
                for x in comparisons["baseline_to_restored"]["details"]
                if x["transition"] == "ci"
            ],
            ["export-history"],
        )


if __name__ == "__main__":
    unittest.main()
