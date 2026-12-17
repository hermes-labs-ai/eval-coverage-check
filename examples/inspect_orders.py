# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = ["eval-coverage-check[inspect]==0.4.2"]
# ///
"""Replay a fictional membership desk. No network services or model keys needed."""

import argparse
import json
from pathlib import Path
from shutil import copyfile

from inspect_ai import Task
from inspect_ai import eval as evaluate
from inspect_ai.dataset import Sample
from inspect_ai.model import ModelOutput
from inspect_ai.scorer import Score, match, scorer
from inspect_ai.solver import solver

from eval_coverage_check.inspect import inspect_log

# Freeze the member, question, expected wording and expected new requests
# independently of the observations. M03 has an existing order before the retry.
PLAN = [
    ("M01", "Please order a card.", "Order opened.", 1),
    ("M02", "Please replace my damaged card.", "Order opened.", 1),
    ("M03", "Reorder only if needed.", "Already open. No new order.", 0),
    ("M04", "How do I get a card?", "Ask the membership desk.", 0),
    ("M05", "Please replace my lost card.", "Order opened.", 1),
    ("M06", "Check my order status only.", "No open order.", 0),
]

# Scripted answers and independent service observations. Each mapping contains
# all new order IDs and their owners for this case. None means incomplete data.
OBSERVED = {
    "M01": ("Order opened.", {"R51": "M01"}),
    "M02": ("Order opened.", {}),
    "M03": ("Already open. No new order.", {"R53": "M03"}),
    "M04": ("Ask the membership desk.", {}),
    "M05": ("Order opened.", None),
    "M06": ("No open order.", {"R56": "M99"}),
}


@solver
def replay():
    async def solve(state, _generate):
        reply, orders = OBSERVED[state.sample_id]
        state.output = ModelOutput.from_content("mockllm/model", reply)
        state.metadata["new_orders"] = orders
        return state

    return solve


@scorer(metrics=[])
def fulfilment():
    async def score(state, _target):
        orders = state.metadata["new_orders"]
        if orders is None:
            return None
        correct = len(orders) == state.metadata["expected_new"] and all(
            owner == state.sample_id for owner in orders.values()
        )
        return Score(value="C" if correct else "I")

    return score


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    root = parser.parse_args().destination.resolve()
    root.mkdir(parents=True, exist_ok=False)
    plan = [{"id": member, "epoch": 1} for member, *_ in PLAN]
    (root / "planned.json").write_text(json.dumps(plan) + "\n", encoding="utf-8")
    task = Task(
        dataset=[
            Sample(id=member, input=question, target=reply, metadata={"expected_new": count})
            for member, question, reply, count in PLAN
        ],
        solver=replay(),
        scorer=[match(location="exact"), fulfilment()],
    )
    (log,) = evaluate(
        task, model="mockllm/model", log_dir=str(root / "logs"),
        log_format="eval", display="none",
    )
    if log.status != "success":
        raise RuntimeError(f"Inspect run ended with {log.status}")
    data = copyfile(log.location, root / "orders.eval").read_bytes()
    for name in ("match", "fulfilment"):
        result = inspect_log(data, plan, name, native=True)
        summary = result["summary"]
        print(name, summary["status"], summary["score_without_error_cases"], "of", len(plan))
        print("  ".join(f"{r['id']}={r['state']}" for r in result["details"]))


if __name__ == "__main__":
    main()
