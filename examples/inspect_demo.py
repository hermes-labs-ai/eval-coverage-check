"""Generate two native Inspect logs using scripted answers and a local Rubric backend."""

import argparse
import json
import subprocess
from pathlib import Path
from shutil import copyfile

from hermes_rubric import backends
from hermes_rubric.integrations.inspect_ai import hermes_rubric_scorer
from inspect_ai import Task
from inspect_ai import eval as evaluate
from inspect_ai.dataset import Sample
from inspect_ai.log import read_eval_log
from inspect_ai.model import ModelOutput
from inspect_ai.scorer import match
from inspect_ai.solver import solver

RUBRIC = {
    "rubric_intent": "Check a one-word answer.",
    "dimensions": [
        {
            "id": key,
            "name": key,
            "description": rule,
            "evidence_instructions": "Quote the answer.",
        }
        for key, rule in (
            ("content", "The answer is blue."),
            ("length", "One word."),
            ("format", "Lowercase letters only."),
        )
    ],
}


class ScriptedGrader:
    """Supply fixed responses at the model boundary. Exercise the real assessment pipeline."""

    name = "coverage-demo"

    def availability(self):
        return True

    def model_id(self):
        return self.name

    def call(self, prompt, max_tokens):
        if "red" in prompt.splitlines():
            raise RuntimeError("Designed grader failure on red")
        dimension = prompt.split("DIMENSION: ")[1].splitlines()[0]
        if "TARGET CONTENT" in prompt:
            return json.dumps(
                {
                    "dim_id": dimension,
                    "evidence_found": True,
                    "confidence": "high",
                    "hedge": False,
                    "citations": [
                        {
                            "quote": "blue",
                            "evidence_id": "S1:E1",
                            "source_class": "other",
                        }
                    ],
                    "evidence_summary": "The answer is blue.",
                }
            )
        return json.dumps(
            {"dim_id": dimension, "score": 8, "score_rationale": "Fixed example."}
        )


@solver
def answer(correct_id):
    async def solve(state, _generate):
        word = "blue" if state.sample_id == correct_id else "red"
        state.output = ModelOutput.from_content("mockllm/model", word)
        return state

    return solve


def verify(root):
    """Run the installed CLI and check both coverage decisions."""

    def check(command, logs, scorer, exit_code, status):
        result = subprocess.run(
            ["eval-coverage-check", command, *logs, "planned.json", scorer],
            cwd=root,
            check=False,
            text=True,
            stdout=subprocess.PIPE,
            timeout=60,
        )
        if result.returncode != exit_code:
            raise RuntimeError(
                f"{command} {scorer} exited {result.returncode}, expected {exit_code}"
            )
        report = json.loads(result.stdout)
        if report["status"] != status or report["planned_cases"] != 2:
            raise RuntimeError(f"Unexpected receipt: {report}")
        return report

    logs = ["before.eval", "after.eval"]
    pair = check("pair", logs, "match", 0, "complete")
    if pair["ci"] != 1 or pair["ic"] != 1:
        raise RuntimeError("Expected one regression and one improvement")
    rubric = "hermes_rubric_scorer"
    if check("pair", logs, rubric, 1, "incomplete")["withheld"] != 2:
        raise RuntimeError("Rubric results must be withheld from C/I comparisons")
    for log in logs:
        samples = read_eval_log(str(root / log)).samples
        scores = {
            sample.scores["match"].value: sample.scores[rubric] for sample in samples
        }
        if (
            scores["C"].value != 8
            or not scores["C"].metadata["hermes_rubric"]["receipt"]
        ):
            raise RuntimeError("Expected an 8/10 Rubric assessment with a receipt")
        if scores["I"].metadata["hermes_rubric"]["reason"] != "grader_failed":
            raise RuntimeError("Expected an explicit grader failure")
        single = check("inspect", [log], rubric, 1, "incomplete")
        states = single["states"]
        if states["scored"] != 1 or states["explicit_unscored"] != 1:
            raise RuntimeError(f"Unexpected Rubric states: {states}")
    print("Verified one C to I, one I to C and one unscored Rubric result per run.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "destination", type=Path, help="A new directory for the plan and logs"
    )
    parser.add_argument(
        "--verify", action="store_true", help="Check receipts with the installed CLI"
    )
    args = parser.parse_args()
    root = args.destination.resolve()
    root.mkdir(parents=True, exist_ok=False)
    plan = [{"id": "a", "epoch": 1}, {"id": "b", "epoch": 1}]
    (root / "planned.json").write_text(json.dumps(plan) + "\n", encoding="utf-8")

    backends.register(ScriptedGrader())
    for name, correct_id in [("before", "a"), ("after", "b")]:
        task = Task(
            dataset=[
                Sample(id=row["id"], input="Reply blue.", target="blue") for row in plan
            ],
            solver=answer(correct_id),
            scorer=[
                match(location="exact"),
                hermes_rubric_scorer(
                    rubric=RUBRIC, backend=ScriptedGrader.name, fail_on_error=False
                ),
            ],
        )
        (log,) = evaluate(
            task,
            model="mockllm/model",
            log_dir=str(root / "logs"),
            log_format="eval",
            display="none",
        )
        if log.status != "success":
            raise RuntimeError(f"Inspect failed for {name}")
        copyfile(log.location, root / f"{name}.eval")

    if args.verify:
        verify(root)


if __name__ == "__main__":
    main()
