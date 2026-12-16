"""Audit three Qdrant runs against the same five planned query IDs."""

import json
from contextlib import closing
from dataclasses import asdict, dataclass

from eval_coverage_check import audit
from eval_coverage_check.core import compare
from qdrant_client import QdrantClient, models

COLLECTION = "support_articles"
UNAVAILABLE_COLLECTION = "support_articles_unavailable"
SCORER = "expected_point_at_1"


@dataclass(frozen=True)
class Query:
    id: str
    text: str
    vector: tuple[float, float]
    scope: str
    expected_point_id: int


# Freeze the roster before executing any queries. IDs come from the evaluation plan.
PLAN = (
    Query("reset-password", "How do I reset my password?", (1.0, 0.0), "account", 101),
    Query("export-history", "How do I export my history?", (0.6, 0.8), "exports", 202),
    Query(
        "download-invoice",
        "Where can I download an invoice?",
        (0.0, 1.0),
        "billing",
        303,
    ),
    Query(
        "change-billing-address",
        "Where can I update my billing address?",
        (0.0, 1.0),
        "billing",
        303,
    ),
    Query(
        "recover-account", "How do I recover my account?", (0.0, 1.0), "account", 404
    ),
)


def seed(client):
    client.create_collection(
        collection_name=COLLECTION,
        vectors_config=models.VectorParams(size=2, distance=models.Distance.COSINE),
    )
    client.upsert(
        collection_name=COLLECTION,
        points=[
            models.PointStruct(id=101, vector=[1.0, 0.0], payload={"scope": "account"}),
            models.PointStruct(id=202, vector=[1.0, 0.0], payload={"scope": "exports"}),
            models.PointStruct(id=303, vector=[0.0, 1.0], payload={"scope": "billing"}),
            models.PointStruct(id=404, vector=[0.0, 1.0], payload={"scope": "account"}),
        ],
    )


def retrieve(client, threshold, *, omit=None, fail=None):
    observations = []
    for query in PLAN:
        if query.id == omit:
            continue
        collection = UNAVAILABLE_COLLECTION if query.id == fail else COLLECTION
        scope_filter = models.Filter(
            must=[
                models.FieldCondition(
                    key="scope", match=models.MatchValue(value=query.scope)
                )
            ]
        )
        try:
            response = client.query_points(
                collection_name=collection,
                query=list(query.vector),
                query_filter=scope_filter,
                score_threshold=threshold,
                limit=1,
                with_payload=False,
            )
        except ValueError as error:
            if (
                collection != UNAVAILABLE_COLLECTION
                or str(error) != f"Collection {collection} not found"
            ):
                raise
            observations.append({"id": query.id, "error": str(error)})
            continue
        observations.append(
            {
                "id": query.id,
                "points": [
                    {"id": point.id, "similarity": round(point.score, 6)}
                    for point in response.points
                ],
            }
        )
    return observations


def normalize(run_id, observations):
    """Adapt retrieval observations using their preassigned query IDs."""
    expected_points = {query.id: query.expected_point_id for query in PLAN}
    records = []
    for row in observations:
        query_id = row["id"]
        if "error" in row:
            records.append(
                {
                    "id": query_id,
                    "epoch": 1,
                    "outcome": "no_scorer_result",
                    "error": True,
                }
            )
            continue
        points = row["points"]
        hit = bool(points) and points[0]["id"] == expected_points[query_id]
        records.append(
            {
                "id": query_id,
                "epoch": 1,
                "outcome": "pass" if hit else "fail",
                "error": False,
            }
        )
    return {
        "schema_version": 1,
        "run": {"id": run_id, "attempt": "1", "scorer": SCORER, "status": "success"},
        "planned": [{"id": query.id, "epoch": 1} for query in PLAN],
        "records": records,
    }


def replay():
    with closing(QdrantClient(":memory:")) as client:
        seed(client)
        baseline = retrieve(client, 0.50)
        candidate = retrieve(
            client, 0.75, omit="change-billing-address", fail="recover-account"
        )
        restored = retrieve(client, 0.75)

    runs = {}
    for run_id, threshold, observations in (
        ("baseline", 0.50, baseline),
        ("candidate", 0.75, candidate),
        ("restored", 0.75, restored),
    ):
        normalized = normalize(run_id, observations)
        runs[run_id] = {
            "score_threshold": threshold,
            "observations": observations,
            "coverage_input": normalized,
            "coverage": audit(normalized),
        }

    return {
        "plan": [asdict(query) for query in PLAN],
        "runs": runs,
        "comparisons": {
            "baseline_to_candidate": compare(
                runs["baseline"]["coverage"], runs["candidate"]["coverage"]
            ),
            "baseline_to_restored": compare(
                runs["baseline"]["coverage"], runs["restored"]["coverage"]
            ),
        },
    }


if __name__ == "__main__":
    print(json.dumps(replay(), indent=2))
