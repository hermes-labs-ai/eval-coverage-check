# /// script
# requires-python = ">=3.12,<3.13"
# dependencies = [
#   "eval-coverage-check==0.3.0", "evalscope==1.15.1",
#   "nltk==3.10.4", "langdetect==1.0.9",
# ]
# ///
"""Replay the cold and complete conditions from modelscope/evalscope#2390."""

import hashlib
import io
import json
import logging
import os
import random
import tempfile
import urllib.request
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from eval_coverage_check import audit
from eval_coverage_check.core import compare

DATA = (
    "https://raw.githubusercontent.com/google-research/google-research/"
    "26d8ccdab6fec61b5c83ad6327ea8bda9e580288/instruction_following_eval/data/"
)
PUNKT = (
    "https://raw.githubusercontent.com/nltk/nltk_data/"
    "550b6625bcef1f2abff2ff770a5a0d272c9c6b2a/packages/tokenizers/punkt_tab.zip"
)
METRIC = "prompt_level_strict"


def fetch(url, digest):
    with urllib.request.urlopen(url, timeout=30) as response:
        data = response.read()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Unexpected content at {url}")
    return data


def inputs():
    prompts = fetch(DATA + "input_data.jsonl",
                    "67ffeee0fcb87c317c5b08a2de85557b4a7e96ada6178aa645b4954fe4b53d49")
    archive = fetch(DATA + "input_response_data_gpt4_20231107_145030.jsonl",
                    "0cff1d1469b774e80296bee20ca696894df35f3c6d6539f2c886d67c07599dcb")
    answers = {r["prompt"]: r["response"] for r in map(json.loads, archive.splitlines())}
    docs = list(map(json.loads, prompts.splitlines()))
    unmatched = [d["key"] for d in docs if d["prompt"] not in answers]
    if len(docs) != 541 or len(answers) != 541 or unmatched != [2785]:
        raise ValueError("Unexpected prompt alignment")
    return [(d, answers[d["prompt"]]) for d in docs if d["prompt"] in answers]


def grade(pairs, directory):
    import nltk
    from evalscope.benchmarks.ifeval.ifeval_adapter import IFEvalAdapter
    from evalscope.utils import resource_utils

    random.seed(42)
    grades = {}
    # Keep the adapter's normal exception handling. Simulate an offline mirror.
    with patch.object(nltk.data, "path", [str(directory)]), patch.object(
        resource_utils, "download_url", side_effect=OSError("offline")
    ):
        for doc, answer in pairs:
            score = IFEvalAdapter.match_score(
                None, answer, answer, {}, SimpleNamespace(metadata=doc)
            )
            grades[doc["key"]] = score.value[METRIC] if score.value else None
    return grades


def receipt(plan, grades, name):
    labels = {1: "pass", 0: "fail", None: "no_scorer_result"}
    run = {
        "schema_version": 1,
        "run": {"id": name, "attempt": "1", "scorer": METRIC},
        "planned": [{"id": key, "epoch": 1} for key in plan],
        "records": [
            {"id": key, "epoch": 1, "outcome": labels[value], "error": False}
            for key, value in grades.items()
        ],
    }
    return audit(run)


def report(plan, cold, complete):
    pair = compare(receipt(plan, cold, "cold"), receipt(plan, complete, "restored"))
    summary = pair["summary"]
    if summary["after"]["status"] != "complete" or summary["status"] == "held" or summary["missing"]:
        raise ValueError("Expected aligned records and a fully graded reference")
    changed = summary["ci"] + summary["ic"]
    paired = summary["cc"] + summary["ii"] + changed
    withheld = summary["withheld"]
    if not paired or not withheld:
        raise ValueError("Expected both paired and ungraded prompts")
    restored = sum(
        row["transition"] == "withheld" and row["after"] == "pass"
        for row in pair["details"]
    )
    for label, side in [("Cold", "before"), ("Restored", "after")]:
        run = summary[side]
        passed = run["states"]["pass"]
        graded = passed + run["states"]["fail"]
        print(f"{label} ({run['status']}): {passed}/{graded} = {passed / graded:.2%}")
    print(f"Changed grades among paired prompts: {changed}/{paired}")
    print(f"Passes among restored prompts: {restored}/{withheld}")


def main(root):
    pairs = inputs()
    plan = [doc["key"] for doc, _ in pairs]
    data = fetch(PUNKT, "e57f64187974277726a3417ca6f181ec5403676c717672eef6a748a7b20e0106")
    # Start cold. Once initialized, the word tokenizer can survive a path change.
    empty = root / "empty"
    empty.mkdir()
    logging.disable(logging.ERROR)  # The adapter logs each expected missing resource.
    cold = grade(pairs, empty)
    logging.disable(logging.NOTSET)
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for name in archive.namelist():
            if name.startswith("punkt_tab/english/"):
                archive.extract(name, root / "tokenizers")
    report(plan, cold, grade(pairs, root))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, HOME=tmp):
        main(Path(tmp))
