"""Run a synthetic support handoff through preflight, assessment and coverage."""

import json
import os
import subprocess
import sys
from hashlib import sha256
from pathlib import Path
from tempfile import mkdtemp

import yaml
from eval_coverage_check import audit

PINS = {
    "lintlang/prompts/support-triage.json": "cf8ab163ef46a7b681d3928d413b3daa3318a4d095d2b545825027ae682cc830",
    "lintlang/promptfooconfig.yaml": "e183bcbecf7a6d8b9e25f495c5f5521c55a7cdff0c47ef93742b32a70500fd9b",
    "hermes-rubric/promptfooconfig.yaml": "cb73e9ea9d4ef191174126acf02ac96db2bda101fbe6cda707e6d3d061d825d1",
    "hermes-rubric/hermes_assert.py": "34f2bff17ffeeaeb52dcc83cd45cf9fc3852e4126392ea599e6ac5770c3a15ab",
    "hermes-rubric/replay_backend.py": "44d925b34368bd9a6e36ab364f4ee9907f957da145a40334cd1fc41c008b7634",
}
PLAN = ["standard", "escalation", "followup"]
BOUND = "Retry the category lookup at most three times. Stop after three failed attempts and return the error."


def require(ok, message):
    if not ok:
        raise ValueError(message)


def prepare(work, run):
    for name, digest in PINS.items():
        data = (work / name).read_bytes()
        require(sha256(data).hexdigest() == digest, f"Unexpected fixture: {name}")
        destination = run / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(data)


def command(cwd, args, expected=0):
    env = dict(
        PATH=os.environ["PATH"],
        HOME=str(cwd),
        PROMPTFOO_PYTHON=sys.executable,
        PROMPTFOO_CONFIG_DIR=str(cwd / "config"),
        PROMPTFOO_LOG_DIR=str(cwd / "logs"),
        PROMPTFOO_DISABLE_UPDATE="1",
        PROMPTFOO_DISABLE_TELEMETRY="1",
        PROMPTFOO_FAILED_TEST_EXIT_CODE="100",
    )
    result = subprocess.run(
        args,
        cwd=cwd,
        env=env,
        timeout=90,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    require(result.returncode == expected, f"{args[0]} exited {result.returncode}: {result.stdout}")
    return result.stdout


def preflight(work, folder):
    prompt = folder / "prompts/support-triage.json"
    good = prompt.read_text(encoding="utf-8")
    scan = [work / "venv/bin/lintlang", "scan", "--fail-on", "review", prompt]
    prompt.write_text(good.replace(BOUND, "Retry until success."), encoding="utf-8")
    require("H2:" in command(folder, scan, 1), "Expected H2 for an unlimited retry")
    print("Blocked before evaluation: H2 (no retry limit).")
    prompt.write_text(good, encoding="utf-8")
    command(folder, scan)
    cli = work / "0.128.0/node_modules/.bin/promptfoo"
    command(folder, [cli, "validate", "config", "-c", "promptfooconfig.yaml"])
    command(
        folder,
        [
            cli,
            "eval",
            "-c",
            "promptfooconfig.yaml",
            "--no-cache",
            "--no-table",
            "--no-share",
            "--no-write",
        ],
    )
    print("Restored retry limit. The ticket appears in the rendered prompt.")


def record(row, case, prompt_id):
    require(row["provider"]["id"] == "echo" and row["promptId"] == prompt_id, "Wrong route")
    require(row["promptIdx"] == 0 and row["prompt"]["label"] == "{{handoff}}", "Wrong prompt")
    require(all(row["testCase"][k] == v for k, v in case.items()), "Test identity mismatch")
    require(row["vars"] == case["vars"], "Case identity mismatch")
    text = case["vars"]["handoff"]
    require(not row["response"].get("error") and row["response"]["output"] == text, "Echo mismatch")

    grade = row["gradingResult"]
    (component,) = grade["componentResults"]
    require([component["assertion"]] == case["assert"], "Wrong scorer")
    metadata = component["metadata"]
    require(metadata["hermes_status"] == "assessed", "No usable assessment")
    result = metadata["hermes_rubric"]
    receipt = result["receipt"]
    require(result["coverage"]["status"] == "complete", "Partial evidence")
    require(receipt["backend"] == "promptfoo-handoff-replay", "Unexpected backend")
    require(
        receipt["inputs"]["target_hash_sha256"] == sha256(text.encode()).hexdigest()[:16],
        "Receipt belongs to a different handoff",
    )
    quotes = [c["quote"] for item in result["evidence_citations"] for c in item["citations"]]
    expected = ["Ticket DEMO-41", "Owner: Support", "Next: confirm the replacement address"]
    passed = text == component["assertion"]["config"]["approved_output"]
    require(quotes == (expected if passed else expected[:1]), "Wrong citations")
    require(result["aggregate"] == (9 if passed else 5), "Unexpected assessment")
    require(
        all(p["score"] == result["aggregate"] / 10 for p in (component, grade, row)),
        "Inconsistent score",
    )
    require(row["success"] is grade["pass"] is component["pass"] is passed, "Inconsistent grade")
    require(row["failureReason"] == int(not passed), "Wrong failure reason")
    if passed:
        require(not row.get("error"), "Unexpected error")
    else:
        require(row["error"] == grade["reason"] == component["reason"], "Unexplained failure")
    return {
        "id": case["vars"]["case_id"],
        "epoch": 1,
        "outcome": "pass" if passed else "fail",
        "error": False,
    }


def check(source, suite):
    require(source["metadata"]["promptfooVersion"] == "0.127.0", "Wrong runner")
    require(
        source["runtimeOptions"]["eventSource"] == "cli"
        and type(source["runtimeOptions"]["repeat"]) is int
        and source["runtimeOptions"]["repeat"] == 1,
        "Expected one CLI repetition",
    )
    require(
        all(source["config"][k] == suite[k] for k in ("prompts", "providers", "tests")),
        "Wrong suite",
    )
    results = source["results"]
    (prompt,) = results["prompts"]
    require(
        results["version"] == 3
        and prompt["provider"] == "echo"
        and prompt["raw"] == "{{handoff}}"
        and prompt["id"] == sha256(b"{{handoff}}").hexdigest(),
        "Wrong export",
    )
    cases = {test["vars"]["case_id"]: test for test in suite["tests"]}
    records = []
    for row in results["results"]:
        key = row["vars"]["case_id"]
        require(key in cases, "Unexpected or duplicate case")
        records.append(record(row, cases.pop(key), prompt["id"]))
    stats = results["stats"]
    passes = sum(r["outcome"] == "pass" for r in records)
    require(
        not cases
        and stats["errors"] == stats["tokenUsage"]["total"] == 0
        and stats["successes"] == passes
        and stats["failures"] == len(records) - passes,
        "Inconsistent totals",
    )
    return audit(
        {
            "schema_version": 1,
            "run": {"id": source["evalId"], "attempt": "1", "scorer": "support-handoff"},
            "planned": [{"id": key, "epoch": 1} for key in PLAN],
            "records": records,
        }
    )["summary"]


def replay(work, folder):
    suite = yaml.safe_load((folder / "promptfooconfig.yaml").read_text(encoding="utf-8"))
    good, weak = suite["tests"][:2]
    for name, samples, counts in [
        ("partial", [good, weak], (1, 1, 1)),
        ("covered", [good, weak, good], (2, 1, 0)),
        ("repaired", [good, good, good], (3, 0, 0)),
    ]:
        suite["tests"] = [
            {**test, "description": key, "vars": {**test["vars"], "case_id": key}}
            for key, test in zip(PLAN, samples)
        ]
        (folder / "suite.json").write_text(json.dumps(suite), encoding="utf-8")
        export = folder / f"{name}.json"
        cli = work / "0.127.0/node_modules/.bin/promptfoo"
        command(
            folder,
            [
                cli,
                "eval",
                "-c",
                "suite.json",
                "--max-concurrency",
                "1",
                "--no-cache",
                "--no-write",
                "--no-table",
                "--no-share",
                "--output",
                export,
            ],
            100 if counts[1] else 0,
        )
        source = json.loads(export.read_bytes())
        summary = check(source, suite)
        require(
            tuple(summary["states"][s] for s in ("pass", "fail", "missing_record")) == counts,
            "Unexpected coverage",
        )
        require(summary["status"] == ("incomplete" if counts[2] else "complete"), "Wrong status")
        (folder / f"{name}-receipt.json").write_text(
            json.dumps(summary, indent=2), encoding="utf-8"
        )
        print(
            f"{name}: {summary['status']}, {counts[0]} pass, {counts[1]} fail, {counts[2]} missing"
        )
    print("Scripted weak handoff: 5/10. Approved handoff: 9/10.")
    print(
        "Verified citations: Ticket DEMO-41 | Owner: Support | Next: confirm the replacement address"
    )
    source["results"]["results"][0]["vars"]["case_id"] = "unknown"
    try:
        check(source, suite)
    except ValueError as error:
        require(str(error) == "Unexpected or duplicate case", "Unexpected rejection")
        print("Rejected a mismatched case ID.")
    else:
        raise ValueError("Accepted an unknown case")


if __name__ == "__main__":
    root = Path(sys.argv[1]).resolve()
    run_dir = Path(mkdtemp(prefix="run-", dir=root))
    print(f"Local evidence: {run_dir}")
    prepare(root, run_dir)
    preflight(root, run_dir / "lintlang")
    replay(root, run_dir / "hermes-rubric")
