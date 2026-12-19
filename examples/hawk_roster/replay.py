"""Exercise Hawk v4.4.0's sample-list command against an in-memory source."""

import json
from importlib.metadata import version
from unittest.mock import AsyncMock, patch

from click.testing import CliRunner
from hawk.cli.cli import list_samples

from check import compare

TARGET = {"eval_set_id": "demo-set", "eval_id": "demo-run", "filename": "routing.eval"}


def listing(rows, *options):
    async def fetch(eval_set_id, _, eval_file, *, limit):
        assert eval_set_id == TARGET["eval_set_id"] and eval_file == TARGET["filename"]
        return rows[:limit]

    # No account, network, saved CLI state, telemetry or model calls.
    with (
        patch.dict("os.environ", {"SENTRY_DSN": ""}),
        patch("hawk.cli.cli._ensure_logged_in", AsyncMock(return_value=None)),
        patch("hawk.cli.config.get_or_set_last_eval_set_id", side_effect=lambda key: key),
        patch("hawk.cli.list.fetch_samples", fetch),
    ):
        result = CliRunner().invoke(list_samples, [
            TARGET["eval_set_id"], "--eval", TARGET["filename"], "--json", *options,
        ])
    if result.exit_code:
        raise RuntimeError("Hawk sample-list fixture failed") from result.exception
    return json.loads(result.output)


def main():
    if version("hawk") != "4.4.0":
        raise RuntimeError("Use METR Hawk v4.4.0 for this replay.")
    # Fix the 17-ticket, three-epoch plan before constructing the fixture.
    plan = {**TARGET, "planned": [
        {"id": f"ticket-{i}", "epoch": epoch}
        for i in range(1, 18) for epoch in (1, 2, 3)
    ]}
    rows = [
        {**TARGET, "id": f"ticket-{i}", "epoch": epoch, "is_provisional": False,
         "is_invalid": False, "scores": []}
        for epoch in (1, 2, 3) for i in range(1, 18)
    ]
    for label, items in (
        ("default", listing(rows)),
        ("limit 52", listing(rows, "--limit", "52")),
        ("repeat", listing(rows[:-1] + [rows[0]], "--limit", "52")),
    ):
        print(label, json.dumps(compare(plan, items)))


if __name__ == "__main__":
    main()
