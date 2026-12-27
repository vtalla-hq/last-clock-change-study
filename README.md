# Last Clock Change

Did ending clock changes alter how much electricity BC and Alberta use, and at which hours?

**Site:** https://last-clock-change.vercel.app, with the progress so far and a sample report made of invented numbers.

**No answer yet.** The pipeline, the checks and the report are built. The main regression isn't, and
demand after 31 October 2026 stays sealed until it is.

## What has been measured

| Question | Result |
|---|---|
| How far off is the second method in 2025, when nothing special happened? | BC -3.50%, Alberta -2.76%. The effect expected from earlier research is 1 to 2%, so it's too rough to confirm one |
| Spark or DuckDB for 2.8 million rows on one computer? | DuckDB: 2.89 s against 16.77 s, same output |

Commands, machine and dates: [docs/RESULTS.md](docs/RESULTS.md) and [spark/TIMING.md](spark/TIMING.md).

## How it works

```
grid operators, weather --> download --> parse --> dbt + DuckDB --> regression, checks --> web page, Excel, Tableau files
                            every version  UTC      tested tables    (regression not
                            is kept                                   written yet)
```

1. BC and Alberta stayed on daylight time on 1 November 2026. Most of Ontario went back an hour, so it is the comparison.
2. The regression will compare after with before, 2026 with 2007 to 2025, and each province with Ontario.
3. Each earlier year then takes a turn as a pretend change. If ordinary years look like 2026, there is nothing to report.

The [plan](ANALYSIS_PLAN.md), with the rule for calling a result, was committed before any November 2026 demand was analysed.

## Run it

Needs [uv](https://docs.astral.sh/uv/). This builds and tests every table on synthetic data:

```
uv run --project dbt python dbt/run.py --only fixtures
```

With real data:

```
python ingest/download.py --backfill
uv run python ingest/parse.py
uv run --project dbt python dbt/run.py
uv run --group analysis python -m analysis.run past
```

To see the report filled with made-up numbers, run `uv run --group analysis python -m analysis.run demo`, then
`uv run --group analysis python -m dashboard.build --results data/results_synthetic --out data/dashboard_synthetic`.

## Limits and what's not done

- The main regression and its fake-date test: [docs/OWNER_TASK.md](docs/OWNER_TASK.md).
- The law changed once. With 19 comparison years, the p-value can't go below 0.05 however large the effect.
- Ontario's own demand reacts to its clock change. Past years are there to cancel that, and may not do so fully.
- The Snowflake target and the [AWS files](infra/README.md) are written and have never been used on a real account.

## Tests

`uv run --group analysis pytest`. The owner's nine tests are skipped until the regression exists, and tests that need real
files are skipped without them. CI also damages the synthetic data on purpose and checks that the right test fails.

## More

[20 questions about the code](docs/DEFEND.md) · [decisions](docs/decisions/) · [sources and traps](docs/DATA_SOURCES.md) ·
[prior art](docs/PRIOR_ART.md)

Built with Python, SQL, dbt, DuckDB, Apache Airflow, Apache Spark, pandas and Terraform.
