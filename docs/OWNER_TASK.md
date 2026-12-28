# Walkthrough: the main estimate and the fake-date test

Claude Code agents wrote this code. This page is for the owner, to be able to explain it. It covers the two functions
in `analysis/main_effect.py` that everything else feeds. All numbers in section 1 are made up for teaching.

| Function | Question it answers |
|---|---|
| `estimate_effect` | How much did demand change because the clocks stayed put? |
| `fake_date_test` | Could an ordinary year have looked like that by chance? |

To follow along, plant an effect in made-up data and get it back:

```python
from analysis.main_effect import estimate_effect
from analysis.panel import study_window
from analysis.synthetic import make_panel
window = study_window(make_panel({"BC": -0.02, "AB": 0.03}))
print(estimate_effect(window).by_region)   # close to -2 and +3
```

## 1. The idea, by hand

Average daily use, invented:

| | Before | After |
|---|---|---|
| BC, 2025 (clocks changed) | 100 | 110 |
| Ontario, 2025 (clocks changed) | 200 | 216 |
| BC, 2026 (clocks **didn't** change) | 100 | 108 |
| Ontario, 2026 (clocks changed) | 200 | 214 |

Demand rises every November because it gets colder. So "BC rose 8%" says nothing yet. Take three differences:

1. **After minus before.** With logs, a difference is roughly a percent change:
   BC 2025 `ln(110/100) = 0.0953`, Ontario 2025 `ln(216/200) = 0.0770`,
   BC 2026 `ln(108/100) = 0.0770`, Ontario 2026 `ln(214/200) = 0.0677`.
2. **BC minus Ontario**, each year: 2025 `0.0953 - 0.0770 = 0.0183`; 2026 `0.0770 - 0.0677 = 0.0093`.
   BC normally rises more than Ontario in November.
3. **2026 minus 2025:** `0.0093 - 0.0183 = -0.0090`, and `exp(-0.0090) - 1` is **-0.9%**.

In words: BC rose 0.9% less than you'd expect from its own past and from Ontario that year.
That is the whole project. The regression does the same with 20 years, 24 hours, weather and holidays at once.

Do this on paper until you can explain the third difference to a friend. Then swap the two 2026 rows and see what happens.

## 2. What each term does

```
log(load) = province x year x hour + province x after x hour + year x after x hour
          + temperature by province + weekday x province + holiday
          + effect[hour] * (treated province and 2026 and after)
```

"A x B x C" means one number for every combination of A, B and C that occurs.

| Term | What it absorbs | Without it |
|---|---|---|
| `province x year x hour` | Each place's normal level at each hour that year: population, economy, habits | Growth over 20 years looks like an effect |
| `province x after x hour` | How that place's day usually changes in November, sunset included | The normal BC autumn is called an effect |
| `year x after x hour` | Anything odd about that November everywhere, such as a national event | A strange 2026 is blamed on clocks |
| heating and cooling degrees, by province | Cold and hot days. Homes are heated differently from place to place, so each province gets its own slope | A mild November looks like savings |
| `weekday x province` | Weekends. Each window has whole weeks, but dropped hours can upset that | A little bias, more noise |
| holiday | Remembrance Day is a holiday in some provinces only | Its dip lands on some provinces |
| `effect[hour]` | **The answer.** 24 numbers for each treated province | |

Why logs: 100 MW is a lot in BC and little in Ontario. Percentages compare fairly.

In 2026 only Ontario tells the model what a clock-changing November looked like. BC and Alberta can't, because each has
its own effect terms there. So everything depends on Ontario being a fair comparison.

## 3. Three choices to defend

**Why is Ontario fair, but not perfect?**
- Fair: it changed clocks as always, publishes hourly demand for all the years, and has weekends and a
  heating season like the others. We remove its Northwest zone, part of which stopped changing too.
- Not perfect: its own demand reacts when its clocks change. Comparing 2026 alone would mix "BC stayed" with "Ontario
  moved". Earlier years fix most of that: Ontario reacted then as well, so its usual reaction cancels.
- Still a risk: something that hits only Ontario, or only the west, in November 2026. More data doesn't
  remove that risk. The Ontario-against-Quebec check looks for the first kind.

**Why no daylight control?** The clock change works by moving sunlight to another hour. If you tell the model to
hold light at 5 pm fixed, you ask "what does the change do, apart from what it does?" and the answer is
pushed toward zero. It's like testing whether umbrellas keep you dry while controlling for wetness. The normal
seasonal loss of light is in `province x after x hour` already.

**Why are default standard errors wrong?** A regression package assumes every row is a fresh piece of evidence.
You have about 80,000 rows, so it reports tiny errors. But the hours of one cold Tuesday move together, and so do all the
days of one odd November. The policy changed **once**, in the two provinces studied. The honest question is "how
big are the shifts in years when nothing happened?", which `fake_date_test` answers.

## 4. How `estimate_effect` works

The plan's regression has about 2,600 columns, nearly all "something x hour". Fitting it in one go works but is slow,
so the code uses two facts.

1. **Hours only meet through the shared terms.** Temperature, weekday and holiday have one effect for the whole day.
   Everything else is separate for each hour. So for each hour the code removes what the hourly terms explain, from
   demand and from the shared terms alike. What's left over gives the shared effects. This is the Frisch-Waugh-Lovell
   theorem: the answer is the same as in the big regression.
2. **Within an hour, the design is the same every day** of a region, year and period. So the fit can use the average of
   those 28 days, weighted by how many days are there. A missing hour just lowers the weight.

Then, in order:
- `require_cells` stops if the event year lacks a region, hour or period. Without it the maths would still return a
  number, and it would mean nothing.
- `shared_terms` builds the temperature, weekday and holiday columns.
- `pinv` solves each hour. The dummies overlap (they add up to the same totals), so there isn't one solution for them, but
  the effect itself is the same in every solution.
- Log effects become percent: `100 * (exp(effect) - 1)`.
- 24 hourly effects become one daily number, weighted by load, because 1% at 6 pm is more electricity than 1% at 3 am. The
  weights leave out the event year, so the effect can't change its own weights.
  Example with two hours: loads 100 and 300, effects -1% and +1% give `(100*-1 + 300*1) / 400 = +0.5%`.

How we know it's right: `test_matches_the_plan_written_as_one_regression` writes the plan's formula out in full with
statsmodels and gets the same 48 numbers, on a smaller table with holes. A separate agent also wrote its own version
before reading this one, and the two agreed on all 19 past years.

## 5. How `fake_date_test` works

Pretend the policy happened in 2007, then in 2008, and so on to 2025. Nothing happened in those years, so what you
measure is ordinary noise.

1. Get the real estimate.
2. **Remove 2026.** Otherwise the real effect leaks into the fake years' comparison.
3. Estimate each remaining year as if it were the event.
4. p-value: the share of **all** estimates, the real one included, at least as large in size as the real one.
5. Range: the real estimate plus or minus the 90th percentile of the absolute fake estimates.

Toy example with four fake years: -1.2, 0.4, 0.9, -0.3, and a real estimate of 1.0.
Sizes: 1.2, 0.4, 0.9, 0.3. One is at least 1.0, plus the real one itself: `p = (1 + 1) / (4 + 1) = 0.40`.
The 90th percentile of the sizes is 1.11, so the range runs from -0.11 to 2.11. Nothing to see there.

Why count the real one? Under "nothing happened", 2026 is one more ordinary year in the list. It also means p
can't be zero. With 19 fake years the smallest possible p is 1/20 = 0.05. More hours of data won't lower it.

## 6. Try to break it

Change one line, run `uv run --group analysis pytest tests/analysis/test_main_effect.py`, and see which test notices:

| Change | Why it's wrong |
|---|---|
| Remove `dummies(year, after)` | A strange 2026 everywhere gets blamed on clocks |
| Remove the weights in `np.average` | Counts a quiet hour as much as a busy one |
| Use `window` for the fake years without removing 2026 | The real effect leaks into the noise |
| Use the 95th percentile | Not what the plan says |

Next: `docs/DEFEND.md`.
