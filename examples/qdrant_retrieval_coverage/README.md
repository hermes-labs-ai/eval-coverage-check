# Did every planned Qdrant query run?

When reviewing a retrieval change, freeze the query IDs and the expected top result before running either configuration. An empty result can be a measured miss. An absent request and an execution error leave different gaps in the evidence.

This example executes five synthetic support queries in [Qdrant Python client local mode](https://pypi.org/project/qdrant-client/1.20.1/). It uses four fixed vectors, a payload scope filter, cosine similarity, and one expected point ID per query. It needs Python 3.12 and the two released packages pinned in [requirements.txt](requirements.txt). After installation the example runs offline in memory without credentials, a server, or models.

Run from this directory.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python replay.py > replay.json
python -m unittest -v
```

The baseline uses a cosine threshold of 0.50 and the candidate uses 0.75. The `export-history` query scopes results to `exports`, where the expected point 202 has cosine similarity 0.60. At 0.75 Qdrant returns an empty list. Other points have similarity 0.80 and the scope filter excludes them. The candidate deliberately skips `change-billing-address` and sends `recover-account` to a collection that does not exist. [Qdrant Query API](https://api.qdrant.tech/api-reference/search/query-points/)

| Planned query ID | Baseline | Candidate | Restored execution |
| --- | --- | --- | --- |
| `reset-password` | Point 101 | Point 101 | Point 101 |
| `export-history` | Point 202 | Empty, graded fail | Empty, graded fail |
| `download-invoice` | Point 303 | Point 303 | Point 303 |
| `change-billing-address` | Point 303 | Missing record | Point 303 |
| `recover-account` | Point 404 | Execution error, no grade | Point 404 |

[replay.py](replay.py) exports each native response under its planned query ID. Repeated result point IDs are possible, including point 303 for two distinct queries. The adapter supplies binary grades for whether the first point matches the expected ID. A completed empty response supplies a fail. The captured execution error supplies an error record without a scorer result. The skipped query has no record. The JSON contains the plan, observations, normalized inputs, coverage reports, and before-to-after comparisons. The published [Eval Coverage Check 0.4.1](https://pypi.org/project/eval-coverage-check/0.4.1/) package calculates coverage via `audit` and pairing via the same `core.compare` routine its Inspect pair API calls.

| Comparison | Candidate records | Candidate grades | Stable passes | Regressions | Missing pairs | Withheld pairs | Status |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Baseline to candidate | 4/5 | 3/5 | 2 | 1 | 1 | 1 | Incomplete |
| Baseline to restored execution | 5/5 | 5/5 | 4 | 1 | 0 | 0 | Complete |

The restored run retains the 0.75 threshold, dispatches the full plan, and uses the populated collection for every query. It makes all five cases comparable and leaves the same threshold-induced regression visible. The report measures coverage of this fixed test plan and its supplied labels.
