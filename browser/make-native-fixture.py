"""Create designed local mock-model logs; no model API or credentials are used.

Each fixture is written as .eval and as JSON. The incomplete plan has two epochs.
"""
import argparse
from importlib.metadata import version
import json
from pathlib import Path

from inspect_ai import Task, eval as evaluate
from inspect_ai.dataset import Sample
from inspect_ai.model import ModelOutput
from inspect_ai.scorer import CORRECT, INCORRECT, Score, accuracy, scorer
from inspect_ai.solver import solver


@solver
def write_answer():
    async def solve(state, _generate):
        answer = "wrong" if state.sample_id == "wrong" else "expected"
        state.output = ModelOutput.from_content("mockllm/model", answer)
        if state.sample_id == "error" and state.epoch == 2:
            raise RuntimeError("Designed fixture error after a partial answer")
        return state
    return solve


@scorer(metrics=[accuracy()])
def grade_answer():
    async def score(state, target):
        if state.sample_id == "missing-score":
            return None
        if state.sample_id == "unscored":
            return Score.unscored(reason="designed_unscored_fixture")
        return Score(value=CORRECT if state.output.completion == target.text else INCORRECT)
    return score


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="a new directory; existing directories are refused")
    args = parser.parse_args()
    if version("inspect-ai") not in ("0.3.295", "0.3.297", "0.3.298", "0.3.299"):
        parser.error("This fixture requires inspect-ai 0.3.295, 0.3.297, 0.3.298 or 0.3.299")
    args.destination.mkdir(parents=True, exist_ok=False)
    cases = {"incomplete": ["ok", "wrong", "missing-score", "unscored", "error", "not-run"], "complete": ["ok", "wrong"]}
    for name, ids in cases.items():
        root = args.destination / name
        epochs = 2 if name == "incomplete" else 1
        root.mkdir()
        # Freeze the plan independently before Inspect selects or executes records.
        (root / "planned.json").write_text(json.dumps([{"id": item, "epoch": epoch} for item in ids for epoch in range(1, epochs + 1)], indent=2) + "\n")
        for log_format in ("eval", "json"):
            task = Task(dataset=[Sample(id=item, input="Return the expected label.", target="expected") for item in ids], solver=write_answer(), scorer=grade_answer())
            logs = evaluate(task, model="mockllm/model", log_dir=str(root / "logs"), log_format=log_format, epochs=epochs, limit=len(ids) - 1 if name == "incomplete" else None, fail_on_error=False, retry_on_error=0, score_on_error=False, display="none")
            print(json.dumps({"fixture": name, "log": str(logs[0].location), "roster": str(root / "planned.json")}))


if __name__ == "__main__":
    main()
