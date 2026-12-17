# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = ["arize-phoenix-client==5.0.0", "eval-coverage-check==0.4.1"]
# ///
"""Replay two independent Phoenix dry runs. All dataset reads stay in memory."""

import json
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path

from eval_coverage_check import audit

DATASET = "routing"
VERSION = "v1"
PLAN = ("refund", "address", "invoice", "return")
RETRY = ("return",)
FIXTURE = Path(__file__).with_name("attempts.json")


def normalize(run, planned, attempt):
    """Project one dry run with one binary evaluator into a checker input."""
    if (run["dataset_id"], run["dataset_version_id"], run["experiment_id"]) != (
        DATASET, VERSION, "DRY_RUN"
    ):
        raise ValueError("Unexpected dataset, version or experiment")

    tasks = {}
    records = {}
    for task in run["task_runs"]:
        key, case = task["id"], task["dataset_example_id"]
        if not isinstance(key, str) or not key.strip() or key in tasks:
            raise ValueError("Invalid or repeated task ID")
        if case not in planned or case in records:
            raise ValueError("Unexpected or repeated example")
        repetition = task["repetition_number"]
        if type(repetition) is not int or repetition != 1 or task["experiment_id"] != "DRY_RUN":
            raise ValueError("Expected one repetition of this dry run")
        tasks[key] = case
        records[case] = {
            "id": case, "epoch": 1, "outcome": "no_scorer_result",
            "error": task.get("error") is not None,
        }

    seen = set()
    for grade in run["evaluation_runs"]:
        key = grade.experiment_run_id
        if grade.name != "exact" or key not in tasks or key in seen:
            raise ValueError("Unexpected, unmatched or repeated grade")
        seen.add(key)
        record = records[tasks[key]]
        if record["error"]:
            raise ValueError("Unexpected evaluation of a failed task")
        if grade.error is not None:
            if grade.result is not None:
                raise ValueError("Conflicting evaluator error and result")
            record["error"] = True
        elif grade.result is not None:
            score = grade.result.get("score")
            if type(score) not in (int, float) or score not in (0, 1):
                raise ValueError("Expected a binary score")
            record["outcome"] = "pass" if score else "fail"

    return {
        "schema_version": 1,
        "run": {"id": f"{DATASET}-{VERSION}", "attempt": attempt, "scorer": "exact"},
        "planned": [{"id": case, "epoch": 1} for case in planned],
        "records": [records[case] for case in planned if case in records],
    }


def experiment(planned, attempt):
    import httpx
    from phoenix.client import Client
    from phoenix.client.resources.datasets import Dataset

    def task(input):
        case = input["ticket"]
        if case == "return" and attempt == "initial":
            raise TimeoutError("Synthetic routing timeout")
        return {"ticket": case, "queue": "refund" if case == "address" else case}

    def exact(output):
        if output["ticket"] == "invoice":
            raise TimeoutError("Synthetic evaluator timeout")
        return output["ticket"] == output["queue"]

    info = {"id": DATASET, "name": "Ticket routing"}
    examples = [
        {"id": case, "input": {"ticket": case}, "output": {}, "metadata": {}}
        for case in PLAN
    ]
    data = {"dataset_id": DATASET, "version_id": VERSION, "examples": examples}

    def read(request):
        # Even in dry-run mode the evaluator reads the dataset and its examples.
        if request.method != "GET" or request.url.query != b"version_id=v1":
            raise ValueError("Unexpected request")
        routes = {"/v1/datasets/routing": info, "/v1/datasets/routing/examples": data}
        return httpx.Response(200, json={"data": routes[request.url.path]})

    selected = [row for row in examples if row["id"] in planned]
    dataset = Dataset(info, {**data, "examples": selected})
    with httpx.Client(base_url="https://offline.invalid", transport=httpx.MockTransport(read)) as http:
        client = Client(http_client=http)
        return client.experiments.run_experiment(
            dataset=dataset, task=task, evaluators=[exact],
            dry_run=len(planned), retries=0, print_summary=False,
        )


def main():
    attempts = []
    for label, roster in (("initial", PLAN), ("retry", RETRY)):
        # The client prints tracebacks for the two deliberate timeouts.
        with redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            run = experiment(roster, label)
        attempts.append(normalize(run, roster, label))
    if attempts != json.loads(FIXTURE.read_text(encoding="utf-8")):
        raise ValueError("Dry runs differ from attempts.json")
    for entry in attempts:
        summary = audit(entry)["summary"]
        states = summary["states"]
        print(
            f"{entry['run']['attempt']}: {summary['score_without_error_cases']}/"
            f"{summary['planned_cases']} scored, {states['pass']} pass, {states['fail']} fail, "
            f"{states['error_without_score']} error without score, "
            f"{states['missing_record']} missing record"
        )


if __name__ == "__main__":
    main()
