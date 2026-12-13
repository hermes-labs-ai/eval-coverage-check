"""Compare two Inspect runs in a local DataFrame. Case IDs may be sensitive."""

import pandas as pd

from eval_coverage_check import check_pair


def comparison_frame(before, after, roster, scorer):
    """Return one row per planned ID and epoch, with nullable C/I changes."""
    result = check_pair(before, after, roster, scorer)
    rows = result["details"]
    table = pd.DataFrame.from_records(
        rows, columns=["id", "epoch", "before", "after", "transition"]
    )
    # A viewer may render numeric 1 and text "1" identically.
    table.insert(
        1, "id_type", ["text" if isinstance(r["id"], str) else "number" for r in rows]
    )
    table["status"] = result["summary"]["status"]
    # Use the audited transition. Recomputing from pass/fail would leak
    # apparently comparable deltas when a duplicate holds the entire run.
    change = {"ci": -1, "ic": 1, "cc": 0, "ii": 0}
    table["delta"] = pd.array(
        [change.get(row["transition"]) for row in rows], dtype="Int8"
    )
    return table
