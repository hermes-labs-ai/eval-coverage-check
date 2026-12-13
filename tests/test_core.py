"""Coverage invariants independent of any producer or CLI."""

import json
import math
import unittest

from eval_coverage_check.core import (
    MAX_BYTES,
    MAX_CASES,
    MAX_LOG_BYTES,
    InputError,
    audit,
    compare,
    parse_input,
)


def case(identifier, epoch=1):
    return {"id": identifier, "epoch": epoch}


def record(identifier, outcome="pass", error=False, epoch=1):
    return {**case(identifier, epoch), "outcome": outcome, "error": error}


def evidence(*records, planned=None, **run):
    return {
        "schema_version": 1,
        "run": {
            "id": "private-run",
            "attempt": "private-attempt",
            "scorer": "private-scorer",
            **run,
        },
        "planned": [case(1)] if planned is None else planned,
        "records": list(records),
    }


class ParserTest(unittest.TestCase):
    def test_strict_json(self):
        for data in (
            b"\xff",
            b"[1,]",
            b"{} []",
            b'"\x00"',
            b'{"x":1,"x":2}',
            rb'[{"a":1,"\u0061":2}]',
            b"[" * 41 + b"0" + b"]" * 41,
            b"[" * 2000 + b"]" * 2000,
        ):
            for native in (False, True):
                with (
                    self.subTest(data=data[:30], native=native),
                    self.assertRaises(InputError),
                ):
                    parse_input(data, native=native)
        self.assertEqual(parse_input(b'\xef\xbb\xbf{"__proto__":1}'), {"__proto__": 1})

    def test_byte_limits(self):
        payload = b"0" + b" " * MAX_BYTES
        with self.assertRaises(InputError):
            parse_input(payload)
        self.assertEqual(parse_input(payload, native=True), 0)
        with self.assertRaises(InputError):
            parse_input(b"0" + b" " * MAX_LOG_BYTES, native=True)

    def test_native_constants_do_not_change_strings(self):
        for data in (b"NaN", b"Inf", b"-Inf", b"Infinity", b"-Infinity"):
            with self.assertRaises(InputError):
                parse_input(data)
        values = parse_input(
            rb'[NaN,Inf,-Inf,Infinity,-Infinity,"\"Inf",-0]', native=True
        )
        self.assertTrue(math.isnan(values[0]))
        self.assertEqual(
            values[1:6], [math.inf, -math.inf, math.inf, -math.inf, '"Inf']
        )
        with self.assertRaises(InputError):
            audit(evidence(record(values[-1])))


class AuditTest(unittest.TestCase):
    def test_typed_identity_epoch_and_order(self):
        source = evidence(
            record(1, "fail", epoch=2),
            record("1"),
            record(1, "scored"),
            planned=[case(1), case("1"), case(1, 2)],
        )
        result = audit(source)
        self.assertEqual(result["summary"]["status"], "complete")
        self.assertEqual(
            [d["state"] for d in result["details"]], ["scored", "pass", "fail"]
        )
        self.assertEqual(result["summary"]["run_status"], "not_supplied")

    def test_partition_and_privacy(self):
        planned = [case(f"private-{n}") for n in range(10)]
        source = evidence(
            record("private-0"),
            record("private-1", "fail"),
            record("private-2", "scored"),
            record("private-3", "unscored"),
            record("private-4", "no_scorer_result"),
            record("private-5", "fail", True),
            record("private-6", "unscored", True),
            record("private-7", "no_scorer_result", True),
            record("private-9"),
            record("private-9", "fail"),
            record(42),
            record(42),
            record(42),
            planned=planned,
        )
        summary = audit(source)["summary"]
        self.assertEqual(summary["status"], "held")
        self.assertEqual(summary["planned_cases"], 10)
        self.assertEqual(summary["supplied_records"], 13)
        self.assertEqual(summary["record_present_cases"], 9)
        self.assertEqual(summary["unambiguous_record_cases"], 8)
        self.assertEqual(summary["score_without_error_cases"], 3)
        self.assertEqual(summary["score_with_error_cases"], 1)
        self.assertEqual(list(summary["states"].values()), [1] * 10)
        self.assertEqual(
            summary["anomalies"],
            {
                "unknown_records": 3,
                "duplicate_identities": 2,
                "duplicate_extra_records": 3,
            },
        )
        self.assertNotIn("private-", json.dumps(summary))

    def test_error_or_gap_is_incomplete(self):
        for source in (
            evidence(),
            evidence(record(1, error=True)),
            evidence(record(1, "unscored")),
            evidence(record(1, "no_scorer_result")),
        ):
            self.assertEqual(audit(source)["summary"]["status"], "incomplete")

    def test_rejects_invalid_schema_without_echoing_values(self):
        for source in (
            None,
            [],
            {**evidence(), "schema_version": True},
            evidence(status=None),
            evidence(id=""),
            evidence(attempt=1),
            evidence(scorer="\ufeff "),
            evidence(status="private-status"),
            evidence(planned=[]),
            evidence(planned=[case(1), case(1.0)]),
            evidence(planned=[case(1)] * (MAX_CASES + 1)),
            evidence(*([record(1)] * (MAX_CASES + 1))),
            evidence(case(1)),
            evidence({**record(1), "private-field": ""}),
            evidence(record(1, error=1)),
            evidence(record(1, [])),
        ):
            with self.assertRaises(InputError) as error:
                audit(source)
            self.assertNotIn("private-", str(error.exception))

    def test_invalid_identity_on_both_sides(self):
        for key, values in (
            ("id", [None, True, 1.5, 2**53, -0.0, "", "\x01", "😀" * 101]),
            ("epoch", [None, True, "1", -1, 0, 1.5, 2**53]),
        ):
            for value in values:
                for side in ("planned", "records"):
                    source = evidence(record(1))
                    source[side][0][key] = value
                    with (
                        self.subTest(key=key, value=value, side=side),
                        self.assertRaises(InputError),
                    ):
                        audit(source)


class ComparisonTest(unittest.TestCase):
    def test_equal_totals_can_include_regressions(self):
        planned = [case(i) for i in range(4)]
        before = audit(
            evidence(
                record(0),
                record(1),
                record(2, "fail"),
                record(3, "fail"),
                planned=planned,
            )
        )
        after = audit(
            evidence(
                record(3, "fail"),
                record(2),
                record(1, "fail"),
                record(0),
                planned=planned,
            )
        )
        result = compare(before, after)
        self.assertEqual(result["summary"]["status"], "complete")
        self.assertEqual(
            [d["transition"] for d in result["details"]], ["cc", "ci", "ic", "ii"]
        )

    def test_hold_withholds_present_pairs_only(self):
        planned = [case(1), case(2)]
        before = audit(evidence(record(1), record(2), planned=planned))
        for status in ("error", "cancelled", "started"):
            after = audit(evidence(record(1), planned=planned, status=status))
            for left, right in ((before, after), (after, before)):
                summary = compare(left, right)["summary"]
                self.assertEqual(summary["status"], "held")
                self.assertEqual(summary["withheld"], 1)
                self.assertEqual(summary["missing"], 1)
                self.assertEqual(summary["cc"], 0)

    def test_no_numeric_threshold(self):
        scored = audit(evidence(record(1, "scored")))
        self.assertEqual(scored["summary"]["status"], "complete")
        pair = compare(scored, scored)["summary"]
        self.assertEqual(pair["status"], "incomplete")
        self.assertEqual(pair["withheld"], 1)

    def test_rejects_different_plans(self):
        for planned in ([case(1), case(2)], [case("1")], [case(1, 2)]):
            with self.assertRaises(InputError):
                compare(audit(evidence()), audit(evidence(planned=planned)))
