# Defend it: 20 questions about this code

For the owner. Practise aloud, with the file open at the line given. Line numbers were checked on 2026-12-27; if the code
moved, search for the function name.

## The idea

**1. What did you measure, in one sentence?**
How daily electricity use in BC and Alberta changed because they stayed on daylight time on 1 November 2026, compared with
their own earlier years and with Ontario. Result: too early to tell. +0.62% a day, range -2.02% to +3.26%.
`ANALYSIS_PLAN.md:8`, `ANALYSIS_PLAN.md:23`

**2. Why is Ontario a fair comparison?**
It changed its clocks as always and publishes hourly demand for every year used. It isn't perfect, because its own demand reacts to
the change. Earlier years show that usual reaction, and it cancels. The Northwest zone is subtracted because part of it stopped
changing too.
`dbt/models/intermediate/int_load_panel_region.sql:14`, `analysis/main_effect.py:24`

**3. Why three differences and not two?**
After minus before removes each province's level. Ontario removes what happened everywhere that autumn. Earlier years remove the
usual gap between BC's autumn and Ontario's. Two differences would call that usual gap an effect.
`docs/OWNER_TASK.md:21`

**4. Why don't you control for daylight?**
Moving sunlight against the clock is how the policy works. Holding it fixed removes the effect. The loader never reads
the sunrise and sunset columns.
`analysis/panel.py:18`, `tests/analysis/test_panel.py:41`

## The statistics

**5. Walk me through your regression.**
Log hourly demand, with a level for each province, year and hour; the usual November shift for each province and hour; and what was odd
about each November everywhere. Then temperature, weekday and holidays. What's left for BC and Alberta after 1 November 2026 is the effect,
one number per hour. It is solved hour by hour, which gives the same answer as one regression with about 2,600 columns.
`analysis/main_effect.py:69`, `docs/OWNER_TASK.md:46`, `docs/OWNER_TASK.md:91`

**6. You have about 80,000 rows. Why not use the standard errors the package gives?**
The policy changed once. Hours in a day move together, and so do days in an odd November, so the rows aren't separate evidence. I
compare 2026 with years when nothing happened.
`docs/decisions/03-fake-years.md:6`, `analysis/synthetic.py:23`

**7. How does the fake-date test work, and what's its weakness?**
Each year from 2007 to 2025 takes a turn as the event, with 2026 removed. 18 of the 19 came out at least as large as 2026, so p is
19/20 = 0.95. Two weaknesses: p can't go below 0.05, however large the effect, and ordinary years vary by up to 2.80%, so a real effect
of 1 to 2% would probably be missed. The fake years also drift: all five from 2021 to 2025 are negative, so p and the range are approximate.
`analysis/main_effect.py:124`, `tests/analysis/test_main_effect.py:99`

**8. When would you say there is no effect?**
When the whole range lies within -1% to +1%. A high p-value alone isn't proof of no effect. Here the range is always 2.64 either way, so
that call could never be made. We noticed before opening the data and wrote it into the plan. So "p = 0.95" means "looks like an
ordinary year", not "nothing happened".
`analysis/results.py:23`, `ANALYSIS_PLAN.md:99`

**9. How do you know your code works before you see real results?**
Made-up data with a planted effect. The tests ask for the same number back, and near zero when nothing was planted. The final
command repeats that check and refuses to unseal if it fails.
`analysis/synthetic.py:18`, `analysis/run.py:74`

**10. What is the synthetic control, and why have it?**
A blend of Ontario zones and Quebec that followed BC or Alberta before the change. The gap afterwards is a second estimate with
different assumptions. Weights are zero or more and add to 1. For 2026 it gave +2.62% for BC and +3.62% for Alberta. Tried on 2025, when
nothing special happened, it gave -3.50% and -2.76%, so numbers that size mean little.
`analysis/synthetic_control.py:55`, `analysis/synthetic_control.py:72`,
`docs/decisions/05-synthetic-control.md:17`

**11. Why drop Alberta's dearest hours, and what's wrong with doing so?**
Some industry cuts use when power is expensive. I drop the top 5% within each year, and the same hours elsewhere. The weakness: prices may
react to the clock change too, so I'm partly selecting on the outcome.
`analysis/checks.py:27`, `docs/decisions/06-price-hours-and-outputs.md:7`

## Honesty

**12. How can I trust that you didn't pick the method after seeing the answer?**
The plan was committed on 26 December, after the change but before the analysis. `git log` shows the order: the regression, its review and the notes on what it can't find all come before the
result. The loader leaves out rows after 31 October 2026. That stops accidents, not cheating: anyone could open the file directly. A few raw
rows were seen while testing downloads, and they're listed.
`analysis/panel.py:34`, `docs/DATA_SOURCES.md:4`, `docs/decisions/04-sealed-data.md:1`

**13. Did AI write this?**
Yes. Claude Code agents wrote most of it: the pipeline, the regression, the checks, the tests and the page. I chose the question, directed the
work and can explain how it works and where it's weak. Say only what's true on the day you're asked.
`README.md:74`

## The data

**14. What was the hardest data problem?**
Hour labels. BC and Alberta print local hour ending, Ontario uses standard time all year, Quebec's history stamps the hour's end.
One hour out would look just like an effect. Everything becomes UTC, and tests check that evening demand rises near dusk.
`ingest/parse.py:62`, `tests/ingest/test_parse.py:66`

**15. How do you get local time right in a year when the rules changed?**
One table of UTC offsets by region and period, made from a pinned time zone package. Models join to it and never use the
database's own time zone rules.
`dbt/models/marts/dim_clock_rule.sql:1`, `dbt/tests/assert_known_change_dates.sql:1`

**16. What happens when an operator corrects old data?**
Every fetched version is kept. A new version counts only if the value changed. The model uses the latest, and each result
records the file's checksum.
`dbt/models/intermediate/int_load_version.sql:14`, `analysis/panel.py:91`

## The tools

**17. Why DuckDB, and what about Spark and Snowflake?**
The hourly history is under 3 million rows and fits on a laptop. The agents timed Spark against DuckDB on the same job and DuckDB was faster.
A Snowflake target is written but has never been run, so I don't claim experience with it from this.
`spark/TIMING.md:7`, `dbt/profiles.yml:11`

**18. Why dbt and Airflow for something this small?**
dbt gives tested, documented tables that every number traces back to. Airflow runs the daily refresh in order and retries. A single
script and a scheduled task would also have worked; learning them was part of the reason.
`dbt/models/marts/_marts.yml:187`, `airflow/dags/last_clock_change.py:51`

**19. What breaks first?**
The sources. They change layouts, and Quebec's live feed keeps two days, so a missed day has to come from another source. A freshness check
stops the run when data is old. With far more data, the regression's memory would go next.
`airflow/check_fresh.py:16`, `docs/DATA_SOURCES.md:26`

**20. What would you do differently?**
Pick your own answer. Honest options: ask early whether Saskatchewan publishes hourly demand, since it never changes clocks; write the synthetic control's
details into the plan, not a later note; follow the result through spring 2027.
`docs/decisions/05-synthetic-control.md:3`, `docs/PRIOR_ART.md:101`

## Before an interview

Explain the path of one number, without notes: BC Hydro's file, `ingest/parse.py`, `fct_load_hour`, `mart_analysis_panel`,
`study_window`, your regression, `data/results/headline.csv`, the web page. Where you get stuck, fix this page.
