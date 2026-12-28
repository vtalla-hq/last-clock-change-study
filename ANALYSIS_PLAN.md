# Analysis plan

Committed before any November 2026 demand was plotted, averaged or modelled. The commit date is
the record. What had been seen by then (a few raw rows printed while testing links) is listed in
`docs/DATA_SOURCES.md`. Later changes go in "Amendments" with a date and reason; nothing above
that heading is edited.

## Question
On 1 November 2026 most of BC and Alberta stayed on daylight time while most of Ontario went back
to standard time. Did staying change how much electricity BC and Alberta used, and at which
hours of the local day?

## Who is compared
- **Treated:** BC (BC Hydro balancing authority) and Alberta (AESO internal load), separately and as
  their simple average. The average is the headline.
- **Comparison:** Ontario minus its Northwest zone, part of which also stopped changing clocks.
- **Secondary comparison:** Quebec, 2019 onward. Its 2026 data comes from a scrape with gaps.
- Left out: Manitoba (also stopped; the brief says it publishes no hourly demand).

Ontario changed its clocks as it always has, so it shows a normal November. It isn't an untouched
place: its own demand reacts to the clock change. That's why the comparison uses past years too.

## Design
A triple difference on log hourly demand, by local clock hour:

1. after minus before the fall clock-change date, within a year;
2. that change in 2026, minus the same change in 2007-2025, when every province fell back;
3. that difference in BC or Alberta, minus the same in Ontario.

- **Date zero:** the first Sunday in November of each year (all years from 2007 on).
- **Before:** the 28 days ending the day before date zero.
- **After (primary):** the 28 days starting the day after date zero. In 2026: 2 to 29 November.
- **After (secondary):** to 31 January, then to the day before 14 March 2027, as data arrives.
- Date zero itself is dropped: it has 25 hours in some places and 24 in others.

Model, one row per province, date and local hour:

    log(load) = province x year x hour  +  province x after x hour  +  year x after x hour
              + temperature (heating and cooling degrees, 24-hour average of each; by province)
              + weekday x province  +  statutory holiday in that province
              + effect[hour] * (treated province and 2026 and after)

**No daylight control.** The project brief asks for one. Moving sunlight relative to the clock is
how this policy works, so controlling for daylight at each clock hour would remove the effect being
measured. Seasonal daylight is already handled by `province x after x hour` from past years.
Daylight is used only to describe the mechanism afterwards.

## Outcomes
- **Primary:** percent change in total daily use, averaged over BC and Alberta.
- **Secondary:** the 24 hourly effects, for each province.
- Expected signs, from Shaffer (2017): BC about -1.3%, not distinguishable from zero in his main
  model; Alberta about +1.5%. Staying on daylight time is the thing he estimated, so signs carry over.

## Uncertainty
One event and two treated provinces, so default standard errors would be far too small. Instead:
- **Randomization over years:** pretend each of 2007-2025 was the treated year, leaving 2026 out,
  and re-estimate. The p-value is the share of all 20 estimates at least as large in size as 2026's.
  The smallest possible p-value is 1/20 = 0.05. That is a hard limit of the design.
- **Range:** the 2026 estimate plus or minus the 90th percentile of absolute placebo estimates.
- **Hourly effects:** compared with the largest hourly effect in each placebo year, which allows for
  looking at 24 hours at once.

## How the result will be called
- **Effect found:** p = 0.05, meaning 2026 is more extreme than all 19 placebo years.
- **No meaningful effect:** the whole range lies within -1% to +1% of daily use.
- **Too early to tell:** anything else. This is a valid result and gets published the same way.

## Checks, published whatever they show
1. Provinces moved together before date zero: the same model on days -56 to -29 against -28 to -1.
2. Fake dates: the 19 placebo years above.
3. Fake treatment: treat Ontario as if it had skipped the change, against Quebec, 2019 onward.
4. Synthetic control built from Ontario's zones (without Northwest) and Quebec.
5. Leave out 2020 and 2021 (pandemic); leave out each year in turn.
6. Hour labels: shift one source by an hour and confirm the tests fail.
7. Alberta's price-responsive industrial load: repeat without the hours in the top 5% of price.

## Updates
The estimate is redrawn weekly as data arrives. Only the primary 28-day window decides the call
above; later windows are labelled secondary. Operator revisions make new data versions, and the
version used is recorded with each result.

## Amendments

### 2026-12-27, before unsealing: details the plan left open
Reason: a reviewer who hadn't written the code compared it with the plan. Nothing above changes. No demand after
31 October 2026 had been plotted, averaged or modelled when this was written.

- **Daily percent:** the 24 hourly effects are weighted by the region's average load at each hour, over the "after"
  days of every year but the event year.
- **Holidays** share one effect across provinces. Heating, cooling and weekday effects are separate for each province.
- **Hourly effects** are compared with the largest of the 48 hourly effects in any fake year.
- **Alberta's dearest hours:** the top 5% is set within each year, over before and after together. Those hours
  are dropped in every region.
- **If "Effect found" and "No meaningful effect" both fit,** the call is "Effect found".
- **The synthetic control** is adjusted for heating degrees. That step was added after its 2025 miss was seen
  (`docs/decisions/05-synthetic-control.md`).
- **A check that can't run** is reported as failed, with the reason.

### 2026-12-27, before unsealing: what this design can and can't find
Reason: the fake years don't use 2026, so the width of the range was already fixed. Better said now than after the result.
Figures are from the third entry in `docs/RESULTS.md`.

- The range will be the estimate plus or minus 2.64 points. That is wider than the -1% to +1% band, so
  **"No meaningful effect" can't be called**, whatever 2026 shows.
- "Effect found" needs an estimate above 2.80% in size. The 1.3% to 1.5% expected from Shaffer (2017) would
  be called "Too early to tell".
- In ordinary years the before-the-change check has been as large as 4.55%, and Ontario against Quebec 2.53%. A
  similar size in 2026 is not a warning by itself.
- The fake years aren't centred on zero throughout: earlier ones lean positive and later ones negative. A negative estimate
  for 2026 is therefore a little easier to get by chance than the p-value says.

### 2026-12-27, after unsealing: one unplanned check, no change to the result
Reason: a reviewer saw that every fake year from 2021 to 2025 is negative, so ordinary years aren't steady over time. The
estimate was run again with only recent years for comparison: +1.28% from 2016 on, +1.58% from 2019 on, +2.23% from 2022 on (fifth entry in
`docs/RESULTS.md`). These were run after the answer was known, so they don't replace the planned +0.62% or its call.
