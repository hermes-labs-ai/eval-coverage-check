# /// script
# requires-python = ">=3.11"
# dependencies = ["eval-coverage-check==0.4.1", "weaviate-client==4.25.1"]
# ///
from argparse import ArgumentParser
from statistics import mean
from uuid import uuid4

import weaviate
from eval_coverage_check import audit
from weaviate.classes.config import Configure, DataType, Property
from weaviate.classes.query import Filter


def main():
    parser = ArgumentParser(description="Check matched query coverage before comparing Recall@1.")
    parser.add_argument("--omit-candidate", action="store_true", help="Skip the archived query on the candidate only.")
    args = parser.parse_args()

    # Each case specifies the index filter and its known relevant document ID.
    questions = (
        ("find-handbook", "current", "handbook"),
        ("find-archived-handbook", "archived", "archive-handbook"),
    )
    plan = [{"id": case_id, "epoch": 1} for case_id, _, _ in questions]
    vector_names = ("baseline", "candidate")
    attempt = uuid4().hex
    collection_name = f"CoverageDemo{attempt}"
    scores = {name: {} for name in vector_names}

    with weaviate.connect_to_local(port=18080, grpc_port=15051) as client:
        collection = client.collections.create(
            collection_name,
            properties=[Property(name="document_id", data_type=DataType.TEXT), Property(name="section", data_type=DataType.TEXT)],
            vector_config=[Configure.Vectors.self_provided(name=name) for name in vector_names],
        )
        try:
            collection.data.insert(
                {"document_id": "handbook", "section": "current"},
                vector={"baseline": [0.0, 1.0], "candidate": [1.0, 0.0]},
            )
            collection.data.insert(
                {"document_id": "faq", "section": "current"},
                vector={"baseline": [1.0, 0.0], "candidate": [0.0, 1.0]},
            )
            for vector_name in vector_names:
                for case_id, section, relevant_id in questions:
                    if args.omit_candidate and vector_name == "candidate" and section == "archived":
                        continue
                    hits = collection.query.near_vector(
                        near_vector=[1.0, 0.0],
                        target_vector=vector_name,
                        filters=Filter.by_property("section").equal(section),
                        limit=1,
                        return_properties=["document_id"],
                    ).objects
                    recall = float(any(hit.properties["document_id"] == relevant_id for hit in hits))
                    scores[vector_name][case_id] = recall
                    print(f"{vector_name} {case_id}: {len(hits)} hits, Recall@1={recall:.1f}")
        finally:
            client.collections.delete(collection_name)

    reports = []
    for name, by_case in scores.items():
        report = audit({
            "schema_version": 1,
            "run": {"id": f"{collection_name}/{name}", "attempt": attempt, "scorer": "Recall@1", "status": "success"},
            "planned": plan,
            "records": [{"id": case_id, "epoch": 1, "outcome": "scored", "error": False} for case_id in by_case],
        })["summary"]
        reports.append(report)
        print(f"{name} coverage {report['status']} ({report['score_without_error_cases']}/{report['planned_cases']} scored, "
              f"{report['states']['missing_record']} missing)")
    if any(report["status"] != "complete" for report in reports):
        print("Recall@1 comparison withheld because a run is incomplete.")
        return 1

    print("Mean Recall@1 on the same questions:")
    for name, by_case in scores.items():
        print(f"  {name} {mean(by_case[case['id']] for case in plan):.2f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
