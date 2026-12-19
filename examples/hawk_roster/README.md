# Does a list of 51 rows cover 51 planned cases?

A team plans to run 17 support tickets three times. Before reading the scores, check whether each **ticket ID and epoch** appears exactly once.

| Synthetic Hawk listing | Rows | Planned cases listed once | Absent | Repeated keys |
| --- | ---: | ---: | ---: | ---: |
| Default limit | 50 | 50 | 1 | 0 |
| Limit raised to 52 | 51 | 51 | 0 | 0 |
| Last case replaced with a repeat of the first | 51 | 49 | 1 | 1 |

In the first listing, the last ticket at epoch 3 falls outside the default window. In the third, ticket 1 at epoch 1 appears twice. Raising the limit solves only the first problem.

## Replay the three listings offline

From the repository root in a fresh Python 3.13 environment, install the [METR Hawk v4.4.0 release](https://github.com/METR/hawk/releases/tag/v4.4.0) and the checker.

```sh
python -m pip install 'hawk[cli] @ https://github.com/METR/hawk/archive/e319f0dda20e8dd78359372f88a10b2ad078807e.zip#subdirectory=hawk' 'eval-coverage-check==0.4.2'
python examples/hawk_roster/replay.py
```

After installation, [the replay](replay.py) exercises the released [sample-list command](https://github.com/METR/hawk/blob/e319f0dda20e8dd78359372f88a10b2ad078807e/hawk/hawk/cli/cli.py#L2582-L2628), including its default limit and JSON rendering. An in-memory fixture supplies synthetic rows up to the requested limit. Account and local configuration calls are stubbed. This tests the CLI with a simulated data source. It makes no request to a Hawk deployment.

## Check a local listing

Use an independent plan from before the run. Keep the original string IDs and integer epochs. Bind the plan to one eval set, eval ID and filename from your run records. Here is a two-case example of `plan.json`.

```json
{
  "eval_set_id": "demo-set",
  "eval_id": "demo-run",
  "filename": "routing.eval",
  "planned": [{"id": "ticket-1", "epoch": 1}, {"id": "ticket-1", "epoch": 2}]
}
```

Use a fresh directory for private files. With an authorized Hawk installation, save the [sample listing](https://hawk.metr.org/user-guide/cli-reference/#hawk-list-samples) as JSON. Substitute your set and filename. Ask for at least one more row than planned when possible. The [filename filter is a search](https://github.com/METR/hawk/blob/e319f0dda20e8dd78359372f88a10b2ad078807e/hawk/hawk/cli/list.py#L324-L337), so the checker verifies all three scope fields on every row.

```sh
hawk list samples demo-set --eval routing.eval --limit 52 --json > samples.json
```

From the repository root, run [the local check](check.py) with the two paths. Only Eval Coverage Check 0.4.2 is needed for this step.

```sh
python examples/hawk_roster/check.py /path/to/plan.json /path/to/samples.json
```

- **Exit 0** means each planned key occurs once and there are no extra keys in the supplied list. This can happen even with zero scores.
- **Exit 1** means keys are missing, repeated or unexpected. Check the limit, selection and import state first. An absent row alone cannot tell you whether a case ran.
- **Exit 2** means the check could not compare the files. Use one evaluation with explicit false values for both `is_provisional` and `is_invalid`. Keep each JSON file within 2 MiB and each list within 10,000 entries. Use a plan with string IDs only. Converting mixed integer and string IDs to text can collapse different cases.

Keep the files private. The checker emits counts and a roster comparison only. It cannot see rows outside the listing, validate scores or prove that a run succeeded. For score coverage, use a [supported full Inspect log](../inspect.md) and the independent roster.
