"""Differential contract tests for the shipped Python and JavaScript CLIs."""

import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

BROWSER = Path(__file__).resolve().parents[1] / "browser"
PLAN = [
    {"id": 1, "epoch": 1},
    {"id": "1", "epoch": 1},
    {"id": 1, "epoch": 2},
    {"id": "PRIVATE-雪", "epoch": 1},
]
SCORER = "PRIVATE-scorer"
HASH_FIELDS = {
    "audit": ("source_sha256",),
    "inspect": ("source_log_sha256", "roster_sha256"),
    "pair": ("before_log_sha256", "after_log_sha256", "roster_sha256"),
}


def encode(value):
    # Include UTF-8 and a trailing newline to detect hashing of reserialized JSON.
    return (json.dumps(value, ensure_ascii=False) + "\n").encode()


def normalized():
    return {
        "schema_version": 1,
        "run": {"id": "PRIVATE-run", "attempt": "1", "scorer": SCORER},
        "planned": PLAN,
        "records": [
            {**row, "outcome": outcome, "error": False}
            for row, outcome in zip(PLAN, ["pass", "fail", "scored", "fail"])
        ],
    }


def log(*values, version="0.3.297"):
    return {
        "version": 2,
        "status": "success",
        "eval": {
            "run_id": "PRIVATE-run",
            "eval_id": "PRIVATE-attempt",
            "packages": {"inspect_ai": version},
            "scorers": [{"name": "judge", "score_name": SCORER}],
        },
        "results": {"total_samples": len(PLAN), "completed_samples": len(values)},
        "samples": [
            {**row, "scores": {SCORER: {"value": value}}}
            for row, value in zip(PLAN, values)
        ],
    }


@unittest.skipUnless(shutil.which("node"), "CLI parity requires Node.js")
class CliParity(unittest.TestCase):
    maxDiff = None

    def check(
        self, command, status, *inputs, strict=False, regression=False, scorer=SCORER
    ):
        code = {"complete": 0, "incomplete": 1, "held": 1, "invalid": 2}[status]
        if regression:
            code = 3
        script = "coverage" if command == "audit" else command
        commands = [
            ["node", BROWSER / f"check-{script}.mjs"],
            [sys.executable, "-m", "eval_coverage_check", command],
        ]
        with tempfile.TemporaryDirectory() as directory:
            args = []
            hashes = {}
            for field, value in zip(HASH_FIELDS[command], inputs, strict=True):
                payload = value if isinstance(value, bytes) else encode(value)
                path = Path(directory) / f"{field}.json"
                path.write_bytes(payload)
                args.append(str(path))
                hashes[field] = hashlib.sha256(payload).hexdigest()
            if command != "audit":
                args.append(scorer)
            if strict:
                args.insert(0, "--fail-on-regression")
            reports = []
            notes = []
            for cli in commands:
                result = subprocess.run(
                    [*cli, *args], check=False, capture_output=True, timeout=15
                )
                self.assertNotIn(b"PRIVATE", result.stdout + result.stderr)
                self.assertEqual(result.returncode, code, (cli, result.stderr))
                note = subprocess.run(
                    [*cli, "--markdown", *args], capture_output=True, timeout=15
                )
                self.assertEqual(note.returncode, code, (cli, note.stderr))
                self.assertNotIn(b"PRIVATE", note.stdout + note.stderr)
                for digest in hashes.values():
                    self.assertNotIn(digest.encode(), note.stdout)
                if code == 2:
                    self.assertEqual(note.stdout, b"")
                    self.assertTrue(note.stderr)
                    self.assertEqual(result.stdout, b"")
                    self.assertTrue(result.stderr)
                    continue
                self.assertFalse(note.stderr)
                self.assertIn(b"#pair=" if command == "pair" else b"#counts=", note.stdout)
                notes.append(note.stdout)
                report = json.loads(result.stdout)
                self.assertEqual(report["status"], status)
                self.assertEqual({key: report[key] for key in hashes}, hashes)
                reports.append(report)
            if reports:
                self.assertEqual(notes[0], notes[1])
                # Dict equality alone treats False and 0 as interchangeable.
                self.assertEqual(
                    json.dumps(reports[0], sort_keys=True, indent=2),
                    json.dumps(reports[1], sort_keys=True, indent=2),
                )
                return reports[0]

    def test_regression_policy(self):
        before = log("C", "I", "I", "C")
        after = log("I", "C", "I", "C")
        default = self.check("pair", "complete", before, after, PLAN)
        flagged = self.check(
            "pair", "complete", before, after, PLAN, strict=True, regression=True
        )
        self.assertEqual(default, flagged)
        self.assertEqual((flagged["ci"], flagged["ic"]), (1, 1))
        self.check("pair", "complete", before, before, PLAN, strict=True)
        self.check("pair", "incomplete", before, log("I"), PLAN, strict=True)
        self.check("pair", "held", before, {**after, "status": "error"}, PLAN, strict=True)
        self.check("pair", "invalid", before, b"{", PLAN, strict=True)

    def test_normalized(self):
        data = normalized()
        self.check("audit", "complete", data)
        records = data["records"]
        records.pop()
        records[1]["error"] = True
        self.check("audit", "incomplete", data)
        records.extend([records[0], {**records[0], "epoch": 3}])
        held = self.check("audit", "held", data)
        self.assertEqual(held["anomalies"]["unknown_records"], 1)
        self.assertEqual(held["states"]["ambiguous_record"], 1)

    def test_invalid_normalized_inputs_have_no_receipt(self):
        valid = encode(normalized())
        cases = {
            "duplicate key": b'{"\\u0073chema_version": 1,' + valid[1:],
            "malformed UTF-8": valid.replace(b"PRIVATE-run", b"PRIVATE-\xff"),
            "oversize": valid.ljust(2**21 + 1),
            "negative zero": valid.replace(b'"id": 1', b'"id": -0'),
            "boolean": valid.replace(b'"id": 1', b'"id": true'),
        }
        for name, payload in cases.items():
            with self.subTest(name=name):
                self.check("audit", "invalid", payload)

    def test_supported_and_refused_producers(self):
        for version in ("0.3.295", "0.3.297", "0.3.298", "0.3.299"):
            with self.subTest(version=version):
                self.check("inspect", "complete", log("C", "I", 1, "C", version=version), PLAN)
        newest = log("C", "I", "I", "C", version="0.3.299")
        for version in ("0.3.296", "0.3.300", "PRIVATE", "0.3.299\n", None, ["0.3.299"]):
            with self.subTest(version=version):
                refused = log("C", "I", "I", "C", version=version)
                self.check("inspect", "invalid", refused, PLAN)
                self.check("pair", "invalid", newest, refused, PLAN)

    def test_refusals_match_in_python_node_and_the_page(self):
        """One text on every route, and never a private label from the log."""
        unknown = "This log comes from an unknown Inspect AI version. "
        local = "This log comes from a local build of Inspect AI "
        cases = [
            ({"version": "0.3.296"}, "This log comes from Inspect AI 0.3.296. "),
            ({"version": "0.3.300"}, "This log comes from Inspect AI 0.3.300. "),
            ({"format": 3}, "Expected Inspect log format 2. This log has format 3."),
            ({"format": "PRIVATE"}, "Expected Inspect log format 2. This log has format unknown."),
            ({"version": "0.3.299rc1"}, "This log comes from Inspect AI 0.3.299rc1. "),
            ({"version": "0.3.299+PRIVATE"}, local + "0.3.299. "),
            ({"version": "0.3.299+PRIVATE\r\u2028"}, local + "0.3.299. "),
            ({"version": "0.3.300.dev1+PRIVATE"}, local + "0.3.300.dev1. "),
        ] + [
            ({"version": version}, unknown)
            for version in (
                "0.3.299PRIVATE", "0.3.299 PRIVATE", "PRIVATE", "0.3.299\n", None, ["0.3.299"],
            )
        ]
        page = Path(__file__).with_name("page_message.mjs")
        python = [sys.executable, "-m", "eval_coverage_check"]

        def output(*command):
            return subprocess.run(
                [str(part) for part in command],
                capture_output=True, text=True, check=False, timeout=15,
            )

        with tempfile.TemporaryDirectory() as directory:
            plan, good, bad = (Path(directory) / name for name in ("plan", "good", "bad"))
            plan.write_bytes(encode(PLAN))
            good.write_bytes(encode(log("C", "I", "I", "C", version="0.3.299")))
            shown = output("node", page, plan, SCORER, good)
            self.assertEqual(shown.stdout, "RESULT Score evidence is complete.\n")
            for change, expected in cases:
                data = log("C", "I", "I", "C", version=change.get("version", "0.3.299"))
                data["version"] = change.get("format", 2)
                bad.write_bytes(encode(data))
                with self.subTest(change=change):
                    cli = output(*python, "inspect", bad, plan, SCORER)
                    node = output("node", BROWSER / "check-inspect.mjs", bad, plan, SCORER)
                    shown = output("node", page, plan, SCORER, bad)
                    prefix = "Coverage input rejected: "
                    self.assertTrue(cli.stderr.startswith(prefix + expected), cli.stderr)
                    self.assertEqual(cli.stderr, node.stderr)
                    self.assertEqual(cli.stderr, prefix + shown.stdout)
                    outputs = [cli, node, shown]
                    for before, after in ((bad, good), (good, bad)):
                        outputs += [
                            output(*python, "pair", before, after, plan, SCORER),
                            output("node", BROWSER / "check-pair.mjs", before, after, plan, SCORER),
                            output("node", page, plan, SCORER, before, after),
                        ]
                    for result in outputs:
                        self.assertIn(expected.strip(), result.stdout + result.stderr)
                        self.assertNotIn("PRIVATE", result.stdout + result.stderr)

    def test_numeric_and_absent_scores(self):
        self.check("inspect", "complete", log(0, 1, 4.5, 10), PLAN)
        data = log(float("nan"), 9, 0)
        data["samples"][1]["error"] = {"message": "PRIVATE-message"}
        data["samples"][2]["scores"] = {}
        states = self.check("inspect", "incomplete", data, PLAN)["states"]
        for key in (
            "explicit_unscored",
            "error_with_score",
            "no_scorer_result",
            "missing_record",
        ):
            self.assertEqual(states[key], 1)

    def test_declared_scorer_without_results_keeps_the_plan(self):
        data = log("I")
        data["samples"][0].pop("scores")
        receipt = self.check("inspect", "incomplete", data, PLAN)
        self.assertEqual(receipt["states"]["no_scorer_result"], 1)
        self.assertEqual(receipt["states"]["missing_record"], 3)
        data["eval"]["scorers"] = []
        self.check("inspect", "invalid", data, PLAN)

    def test_ambiguous_declaration_and_numeric_overflow(self):
        for alias in ([], {}, float("nan")):
            with self.subTest(score_name=alias):
                data = log("C", "I", "C", "I")
                data["eval"]["scorers"][0]["score_name"] = alias
                self.check("inspect", "invalid", data, PLAN)
        self.check("inspect", "invalid", log(10**320, 1, 0, 0), PLAN)

    def test_repeated_scorers_do_not_combine_passes(self):
        # Three rows get the appended grade under the original key. On
        # the already-scored fourth row the same pass uses a suffix.
        valid = log("C", "I", "I", "C")
        split = log("C", "I", "I", "C")
        split["eval"]["scorers"] = [{"name": SCORER}, {"name": SCORER}]
        split["samples"][-1]["scores"][SCORER + "1"] = {"value": "I"}
        self.check("inspect", "invalid", split, PLAN)
        self.check("pair", "invalid", valid, split, PLAN)
        self.check("pair", "invalid", split, valid, PLAN)

    def test_scorer_names_after_rescoring(self):
        data = log("C", "I", "I", "C")
        # Explicit distinct names disambiguate repeated functions.
        first = data["eval"]["scorers"][0]
        second = {"name": first["name"], "score_name": "other"}
        data["eval"]["scorers"].append(second)
        self.check("inspect", "complete", data, PLAN)
        second["score_name"] = SCORER
        self.check("inspect", "invalid", data, PLAN)
        data["eval"]["scorers"] = [{"name": "other"}] * 2 + [first]
        self.check("inspect", "complete", data, PLAN)

    def test_generated_suffix_can_shift_between_samples(self):
        data = log("C", "I", "I", "C")
        data["eval"]["scorers"] = [{"name": SCORER}] * 2
        for suffix, status in [
            ("1", "invalid"),
            ("12", "invalid"),
            ("0", "complete"),
            ("_v2", "complete"),
        ]:
            with self.subTest(suffix=suffix):
                for sample in data["samples"]:
                    sample["scores"][SCORER + suffix] = {"value": "C"}
                self.check("inspect", status, data, PLAN, scorer=SCORER + suffix)

    def test_invalidated_evidence_never_passes(self):
        valid = log("C", "C", "C", "C")
        bad = log("C", "C", "C", "C")
        bad["samples"][0]["invalidation"] = {"reason": "PRIVATE-reason"}
        self.check("inspect", "invalid", bad, PLAN)
        self.check("pair", "invalid", valid, bad, PLAN)
        self.check("inspect", "invalid", {**valid, "invalidated": True}, PLAN)

    def test_pair_uses_identity_and_holds_entire_comparison(self):
        before = log("C", "I", "C", "I", version="0.3.295")
        after = log("I", "C", "C", "I")
        after["samples"].reverse()
        pair = self.check("pair", "complete", before, after, PLAN)
        self.assertEqual([pair[k] for k in ("cc", "ci", "ic", "ii")], [1, 1, 1, 1])
        partial = log("I", 10, "C")
        pair = self.check("pair", "incomplete", before, partial, PLAN)
        self.assertEqual((pair["missing"], pair["withheld"]), (1, 1))
        after["status"] = "cancelled"
        pair = self.check("pair", "held", before, after, PLAN)
        self.assertEqual(pair["withheld"], len(PLAN))
