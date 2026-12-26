# Your task: the main estimate and the fake-date test

You write two functions in `analysis/main_effect.py`. Everything around them is built and waits for them.
All numbers in this guide are made up for teaching.

| Part | Function | Question it answers |
|---|---|---|
| 1 | `estimate_effect` | How much did demand change because the clocks stayed put? |
| 2 | `fake_date_test` | Could an ordinary year have looked like that by chance? |

**Rules while you work**
- Use made-up data (`analysis/synthetic.py`) until every test passes.
- Never pass `unseal=True`, never use `--unseal`, and don't look at November 2026 demand yet. The plan was
  committed first so that nobody can bend the model toward a nicer answer. That includes you.
- `ANALYSIS_PLAN.md` decides the model. If you must change it, add a dated entry under "Amendments".

## Set up

```
uv sync --group analysis
uv run --group analysis python -m pytest -q tests/analysis
```

Nine tests are skipped. They are yours. Look at your input with this:

```python
from analysis.panel import study_window
from analysis.synthetic import make_panel
window = study_window(make_panel({"BC": -0.02, "AB": 0.03}))
print(window.head(), window.shape)
```

You planted effects of -0.02 and +0.03 (in logs), so you know the right answer.

## Step 1: the idea, by hand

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

Do this on paper until you can explain step 3 to a friend. Then swap the two 2026 rows and see what happens.

## Step 2: what each term does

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

## Step 3: be ready to defend three choices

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
days of one odd November. The policy changed **once**, in two provinces. The honest question is "how
big are the shifts in years when nothing happened?", which is part 2.

## Step 4: write `estimate_effect`

The input and output columns are listed at the top of `analysis/main_effect.py`.

Work up to it:
1. Keep only the regions named in `treated` and `comparison`.
2. Try a small version: one treated province, one hour of the day, no weather. Compare its answer with averages you
   take by hand, as in step 1. With complete data the two should agree.
3. Add terms one at a time. Check against planted effects after each.
4. Go to all hours, then both provinces in **one** model.

From log effect to percent: `100 * (exp(effect) - 1)`.

From 24 hourly effects to one daily number, weight by load, because 1% at 6 pm is more electricity than 1% at 3 am.
Weights: that region's average `load_mw` at each hour, over the "after" rows of every year **except** `event_year`.
Example with two hours: loads 100 and 300, effects -1% and +1% give `(100*-1 + 300*1) / 400 = +0.5%`.

`by_region` holds each province's daily number. `daily_pct` is their plain average.

**Hints**
- *Your computer runs out of memory.* All terms together make about 80,000 rows by 2,000 columns, or about
  1.3 GB as ordinary numbers. Nearly all are zeros: look up `scipy.sparse`.
- *There's a shortcut.* The biggest term, `province x year x hour`, is just a separate average for each group. Search for
  "Frisch-Waugh-Lovell" and "within transformation". What happens if you subtract each group's mean
  from **both** sides? This can cut the columns by more than half. Part 2 fits the model 19 more times, so it's worth it.
- *"Singular matrix".* Some columns repeat others: once you know a province's 24 "after" numbers and the
  year's, one is spare. Cooling degrees can be all zero in November. Either leave one of each set out or use a
  least-squares routine that copes with it. Then check that the **effect** columns still have one clear answer.
- *Statsmodels formulas* read nicely and are fine for the small version. The full model may not fit in memory that way.
- *Use `is_after`*, not `days_from_change > 0`. The pre-trend check redefines "after" and calls your function.
- *Use the arguments.* Another check calls you with `treated=("ON_EX_NW",)` and `comparison="QC"`.
- *Don't add a random seed.* The same table must always give the same answer.

Delete the `@part_1` lines in `tests/analysis/test_main_effect.py` as you go and run:

```
uv run --group analysis python -m pytest -q tests/analysis/test_main_effect.py
```

| Failing test | Look at |
|---|---|
| planted hourly effects | A missing term, or the order of your hours |
| weighted by load | Weights, or averaging logs where you should average percentages |
| who and when | A hard-coded "BC", "ON_EX_NW" or 2026 |
| `is_after` and input alone | You used `days_from_change`, or added a column to `window` without copying |

## Step 5: write `fake_date_test`

Pretend the policy happened in 2007, then in 2008, and so on to 2025. Nothing happened in those years, so what you
measure is ordinary noise.

1. Get the real estimate for `event_year`.
2. **Remove `event_year` from the table.** Otherwise the real effect leaks into the fake years' comparison.
3. For each remaining year, call `estimate_effect` with that year as the event. Keep `daily_pct` and the largest
   absolute hourly effect.
4. p-value: the share of **all** estimates, the real one included, that are at least as large in size as the real one.
5. Range: the real estimate plus or minus the 90th percentile of the absolute fake estimates (`numpy.percentile`
   with its default setting).

Toy example with four fake years: -1.2, 0.4, 0.9, -0.3, and a real estimate of 1.0.
Sizes: 1.2, 0.4, 0.9, 0.3. One is at least 1.0, plus the real one itself: `p = (1 + 1) / (4 + 1) = 0.40`.
The 90th percentile of the sizes is 1.11, so the range runs from -0.11 to 2.11. Nothing to see there.

Why count the real one? Under "nothing happened", 2026 is one more ordinary year in the list. It also means p
can't be zero. With 19 fake years the smallest possible p is 1/20 = 0.05. More hours of data won't lower it.

Delete the `@part_2` lines and run the tests again.

## Step 6: before you unseal

1. All nine tests pass, and `uv run --group analysis ruff check analysis` is clean.
2. Explain each row of the step 2 table aloud, without notes.
3. Commit your code. The commit must come **before** you see the answer.
4. Then, once:
   ```
   uv run --group analysis python -m analysis.run final --unseal
   ```
   It first tests your code on made-up data and stops if a planted effect is missed. Then it checks that the 28
   days are complete, runs the plan's checks and adds the result to `docs/RESULTS.md`.
5. Publish what comes out. "Too early to tell" is a real answer. If you find a bug afterwards, fix it, say so
   under "Amendments", and keep both entries in the log.

Next: `docs/DEFEND.md`.
