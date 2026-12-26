# Did staying on daylight time change how much electricity BC and Alberta use?

*Template. Text in [brackets] is filled from `data/results/` after the final run. Delete this line and any
option not used. Keep it to two pages.*

**To:** [reader]  **From:** [owner]  **Date:** [date]  **Data version:** [from docs/RESULTS.md]

## The short answer

[Pick the sentence that matches `verdict` in headline.csv. Don't soften or strengthen it.]

- *Effect found:* Staying on daylight time went with [more / less] electricity use: about [daily_pct]% a day,
  with a plausible range of [low]% to [high]%. No earlier year showed a shift this large.
- *No meaningful effect:* Any change in daily use was small. The plausible range, [low]% to [high]%, lies wholly
  within the limits we set beforehand.
- *Too early to tell:* Our best estimate is [daily_pct]% a day, but ordinary year-to-year changes are large enough
  to hide or imitate that. The plausible range is [low]% to [high]%.

## What happened

On 1 November 2026 most of Canada's clocks went back an hour. Those in most of BC and Alberta didn't. For anyone
there with a fixed schedule, winter mornings became darker and evenings lighter. That could move
electricity use from evening to morning, change the total, or do neither.

## How we checked

We compared the 28 days before the change with the 28 days after it. Autumn always brings colder, darker days, so a
plain before-and-after would mislead. We made two corrections:

- **Earlier years.** In every earlier autumn studied, BC and Alberta did change their clocks. That shows what a
  normal November looks like.
- **Ontario.** It changed its clocks as usual in 2026. If something else moved demand across the country, Ontario
  should show it too.

We also adjusted for temperature, day of the week and holidays. The method was written down before
we looked at the results.

## What we found

**Daily use.** [One sentence each for BC, Alberta and their average, from headline.csv.]

**Time of day.** [Which hours went up or down, from hourly.csv. Mention only hours outside the range seen in the
fake years. If none are, say so.]

[Chart: effect by hour, from the web page.]

**Next to earlier research.** A 2017 study by Blake Shaffer predicted [direction and size for each province, from
docs/PRIOR_ART.md]. Our result [agrees / disagrees / can't tell].

## How sure are we?

We ran the same calculation on each earlier year, when nothing unusual happened. [Number] of [number] of those fake
years gave a shift as large as the real one.

[One line for each other check that changed the answer, from checks.csv and synthetic_control.csv. If they
all agree, say that in one line.]

## What this can't tell you

- It covers one change, two provinces and one autumn. Habits may still adapt.
- It is about how much electricity was used. It doesn't measure bills, emissions, sleep or road safety.
- Ontario is a fair comparison, not a perfect one: its own demand responds when its clocks change.
- Manitoba also stopped changing its clocks but isn't included, because we had no hourly data for it.

## What to do with this

[One or two sentences for this reader. If the answer is "too early to tell", say when it will be checked again.]

Method and code: [link]. Every number here is in the workbook, on the sheet named in brackets above.
