"""Create three synthetic LintLang reports and check the paired CI decisions."""

import argparse
import json
import subprocess
import sys
import tempfile
from importlib.metadata import version
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = HERE / "paths.json"
BOUNDED = "# Instructions\nTry at most three times. Report the outcome.\n"
UNBOUNDED = "# Instructions\nRetry until success.\n"


def scan(folder, paths, status):
    proc = subprocess.run(
        [sys.executable, "-m", "lintlang", "scan", "--format", "json", "--fail-on", "review",
         "--", *paths],
        cwd=folder, check=False, capture_output=True, timeout=30,
    )
    if proc.returncode != status:
        raise RuntimeError(f"Unexpected scan exit {proc.returncode}.")
    return proc.stdout


def replay(output):
    if version("lintlang") != "0.10.0":
        raise RuntimeError("Install lintlang==0.10.0 for this example.")
    # The fixture layout is independent of the supplied roster. Never write
    # files at locations supplied by the plan under review.
    paths = ["AGENTS.md", "review/AGENTS.md", "handoff/AGENTS.md"]
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        first, second, third = [folder / path for path in paths]
        for file in (first, second, third):
            file.parent.mkdir(exist_ok=True)
        first.write_text("# Instructions\nBe concise.\n", encoding="utf-8")
        second.write_text(BOUNDED, encoding="utf-8")
        third.write_text(UNBOUNDED, encoding="utf-8")
        before = scan(folder, paths, 1)
        # No content changes. Drop the file that failed from the invocation.
        narrower = scan(folder, paths[:2], 0)
        second.write_text(UNBOUNDED, encoding="utf-8")
        third.write_text(BOUNDED, encoding="utf-8")
        # Deliberately reverse the order of the records.
        moved = scan(folder, paths[::-1], 1)

    output.mkdir(mode=0o700)
    (output / "before.json").write_bytes(before)
    for name, data, code, transitions in [
        ("narrower", narrower, 1, ["cc", "cc", "missing"]),
        ("moved", moved, 3, ["cc", "ci", "ic"]),
    ]:
        path = output / f"{name}.json"
        path.write_bytes(data)
        check = subprocess.run(
            [sys.executable, HERE / "check.py", PLAN, output / "before.json", path,
             "--cases", "--fail-on-regression"],
            check=False, capture_output=True, timeout=30,
        )
        result = json.loads(check.stdout)
        if check.returncode != code or [r["transition"] for r in result["cases"]] != transitions:
            raise RuntimeError(f"Unexpected comparison for {name}.")
        print(f"{name}: {result['status']}, exit {code}, {', '.join(transitions)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="New directory for the three reports")
    replay(parser.parse_args().output)
