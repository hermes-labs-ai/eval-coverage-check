# /// script
# requires-python = ">=3.12"
# dependencies = ["eval-coverage-check==0.3.0", "lm-eval==0.4.13"]
# ///
"""Reorder a local lm-eval 0.4.13 task and compare its native sample logs."""

import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from eval_coverage_check import audit
from eval_coverage_check.core import compare

HERE = Path(__file__).resolve().parent


def run(directory, cases):
    directory.mkdir()
    (directory / "cases.jsonl").write_text(
        "".join(json.dumps(case) + "\n" for case in cases), encoding="utf-8"
    )
    (directory / "task.yaml").write_bytes((HERE / "task.yaml").read_bytes())
    process = subprocess.run(
        [
            sys.executable,
            "-m",
            "lm_eval",
            "run",
            "--model",
            "dummy",
            "--tasks",
            "./task.yaml",
            "--log_samples",
            "--output_path",
            "out",
        ],
        cwd=directory,
        env=dict(os.environ, HF_HUB_OFFLINE="1", HF_DATASETS_OFFLINE="1"),
        check=False,
        timeout=180,
        capture_output=True,
        text=True,
    )
    if process.returncode:
        raise RuntimeError(process.stdout + process.stderr)
    (log,) = directory.glob("out/*/samples_stable_ids_*.jsonl")
    return [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]


def normalize(plan, samples, name):
    by_id = {case["id"]: case for case in plan}
    records = []
    for sample in samples:
        case = sample["doc"]
        score = sample["exact_match"]
        if (
            case != by_id.get(case["id"])
            or sample["target"] != case["answer"]
            or sample["arguments"]["gen_args_0"]["arg_0"] != case["question"]
            or sample["filter"] != "none"
            or sample["metrics"] != ["exact_match"]
            or type(score) not in (int, float)
            or score not in (0, 1)
        ):
            raise ValueError("Unexpected task input or grade")
        records.append(
            {
                "id": case["id"],
                "epoch": 1,
                "error": False,
                "outcome": "pass" if score else "fail",
            }
        )
    return audit(
        {
            "schema_version": 1,
            "run": {"id": name, "attempt": "1", "scorer": "exact_match"},
            "planned": [{"id": case["id"], "epoch": 1} for case in plan],
            "records": records,
        }
    )


def main():
    plan = [
        json.loads(line)
        for line in (HERE / "planned.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    with TemporaryDirectory() as root:
        before = run(Path(root) / "before", plan)
        after = run(Path(root) / "after", reversed(plan))

    # Deliberately wrong join, used only as a negative control.
    left, right = [
        {s["doc_id"]: s["exact_match"] for s in rows} for rows in (before, after)
    ]
    if left != {0: 1, 1: 0} or right != {0: 0, 1: 1}:
        raise ValueError("Expected two opposite positional changes")
    print("By doc_id: one apparent regression and one apparent improvement")

    baseline = normalize(plan, before, "before")
    partial = [s for s in after if s["doc"]["id"] != "laugh"]
    for label, rows, expected in [
        ("By case ID", after, ("complete", 1, 1, 0, 0, 0)),
        ("Drop one record", partial, ("incomplete", 0, 1, 0, 0, 1)),
    ]:
        summary = compare(baseline, normalize(plan, rows, "after"))["summary"]
        result = {k: summary[k] for k in ("status", "cc", "ii", "ci", "ic", "missing")}
        if tuple(result.values()) != expected:
            raise ValueError(result)
        print(label, result)


if __name__ == "__main__":
    main()
