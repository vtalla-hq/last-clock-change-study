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
None.
