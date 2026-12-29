# Last Clock Change

Did staying on daylight time in November 2026 change how much electricity BC and Alberta use?

**Too early to tell.** The best estimate is +0.62% a day, but the range runs from -2.02% to +3.26%, and 18 of the 19
earlier years moved at least that far with no policy at all.

**See it:** https://last-clock-change.vercel.app

## Results

| Question | Result |
|---|---|
| Change in daily use, average of BC and Alberta, 2 to 29 November 2026 | +0.62%, range -2.02% to +3.26%, p = 0.95 |
| Each province alone (no range of its own) | BC +1.36%, Alberta -0.13% |
| Does any hour of the day stand out? | No. The largest is BC at 18:00, +3.37%. Ordinary years reach 5.83% |
| Does a second method agree? | It gives BC +2.62%, Alberta +3.62%. In 2025, with nothing to find, it was off by -3.50% and -2.76%, so it settles nothing |
| Spark or DuckDB for 2.8 million rows on one computer? | DuckDB: 2.89 s against 16.77 s, same output |

Every number, with its command, machine and date: [docs/RESULTS.md](docs/RESULTS.md) and [spark/TIMING.md](spark/TIMING.md).

## How it works

```
grid operators, weather --> download --> parse --> dbt + DuckDB --> regression, checks --> web page, Excel, CSV files
                            every version  UTC      tested tables
                            is kept
```

1. BC and Alberta stayed on daylight time on 1 November 2026. Most of Ontario went back an hour, so it is the comparison.
2. The regression compares after with before, 2026 with 2007 to 2025, and each province with Ontario. It adjusts for
   temperature, weekday and holidays.
3. Each earlier year then takes a turn as a pretend change. That shows how far ordinary years move.

The [plan](ANALYSIS_PLAN.md) and the rule for calling a result were committed on 26 December 2026: after the change itself, but
before any of that November's demand was analysed. The code was written and reviewed on
made-up data and earlier years, then November 2026 was opened once, from commit `072cf8f`. Separate agents
wrote their own versions of the regression, and got the same numbers for the 19 earlier years and then for 2026.

## Run it

Needs [uv](https://docs.astral.sh/uv/). This runs the tests on made-up data. One test plants an effect and gets it back. Tests that read the grid operators' real files are skipped until you download them:

```
uv run --group analysis pytest
```

With real data:

```
python ingest/download.py --backfill
uv run --with xlwt==1.3.0 python tests/ingest/make_fixtures.py   # small samples for the skipped tests
uv run python ingest/parse.py
uv run --project dbt python dbt/run.py
uv run --group analysis python -m analysis.run final --unseal
uv run --group analysis python -m dashboard.build --results data/results --out site
```

Operators revise old numbers, so a later download can give a slightly different answer.

## Limits

- **It can only find large effects.** "Effect found" needed more than 2.80% in size. Earlier research expected 1 to 2%. The
  range is also too wide to ever call "no meaningful effect". Both were written down before the data was opened.
- One event, and two provinces that can be studied. With 19 earlier years, the p-value can't go below 0.05 however large the effect.
- **It depends on which earlier years count as normal.** Every pretend change from 2021 to 2025 came out negative. An unplanned
  check with only recent years gives +1.28% (from 2016) to +2.23% (from 2022). So p = 0.95 and the range are approximate.
- p = 0.95 means 2026 looks like an ordinary year. It isn't evidence that nothing changed.
- Ontario's own demand reacts to its clock change. Earlier years are there to cancel that, and may not do so fully.
- Only the first 28 days are used. The plan's later windows, to January and to March, haven't been run.
- Reuse terms differ by source, and two are unconfirmed: [sources](docs/DATA_SOURCES.md#whose-data-and-on-what-terms).
- Manitoba also stopped changing its clocks and isn't included.
- The Snowflake target and the [AWS files](infra/README.md) are written and have never been used on a real account.

## How this was made

Claude Code agents did most of the work: the pipeline, the regression, the checks, the page and these documents. The owner
chose the question and directed them. Agents that hadn't written the code recomputed the results and reviewed it.

## More

[How the regression works](docs/OWNER_TASK.md) · [20 questions about the code](docs/DEFEND.md) · [decisions](docs/decisions/) ·
[sources and traps](docs/DATA_SOURCES.md) · [prior art](docs/PRIOR_ART.md)

Built with Python, SQL, dbt, DuckDB, Apache Airflow, Apache Spark, pandas and Terraform.
