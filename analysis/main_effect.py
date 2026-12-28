"""The main estimate and the fake-date test, as ANALYSIS_PLAN.md defines them.

Input, for both functions: the table from analysis.panel.study_window. One row per region, date and local hour:

    region               str    "BC", "AB", "ON_EX_NW" (Ontario minus Northwest) or "QC"
    year                 int    year of the November clock change, 2007 to 2026 (Quebec from 2019)
    local_date           date
    days_from_change     int    never 0
    is_after             bool   use this for "after", never days_from_change: the pre-trend check redefines it
    local_hour           int    0 to 23
    load_mw              float  above zero
    heating_degrees_24h  float  no blanks
    cooling_degrees_24h  float  no blanks, often all zero
    weekday              int    1 Monday to 7 Sunday
    is_holiday           bool

Don't change the table you are given: the checks reuse it. Ignore regions not named in the arguments.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd

TREATED = ("BC", "AB")
COMPARISON = "ON_EX_NW"


@dataclass(frozen=True)
class Effect:
    """All values are percent: 1.5 means 1.5% more electricity than expected."""
    daily_pct: float  # simple average of by_region["daily_pct"]
    by_region: pd.DataFrame  # one row per treated region: region, daily_pct
    hourly: pd.DataFrame  # 24 rows per treated region: region, local_hour, pct


@dataclass(frozen=True)
class FakeDates:
    placebos: pd.DataFrame  # one row per fake year, in order: year, daily_pct, max_abs_hourly_pct
    p_value: float  # share of all estimates, the real one included, at least as large in size as the real one
    low: float  # real estimate minus the 90th percentile of the absolute placebo estimates
    high: float  # real estimate plus the same


def dummies(*keys):
    """One 0/1 column for every combination of the keys that occurs."""
    codes = pd.MultiIndex.from_arrays(keys).factorize()[0]
    return np.eye(codes.max() + 1)[codes]


def shared_terms(rows):
    """The plan's terms that don't vary by hour: temperature and weekday, each by province, and holidays."""
    columns = [rows["is_holiday"]]
    for region in rows["region"].unique():
        here = rows["region"].eq(region)
        columns += [rows[c] * here for c in ("heating_degrees_24h", "cooling_degrees_24h")]
        columns += [here & rows["weekday"].eq(day) for day in range(2, 8)]  # Monday is the baseline
    return np.column_stack(columns).astype(float)


def require_cells(rows, event_year):
    """The effect needs every region, hour and period in the event year and in at least one other year."""
    needed = rows["region"].nunique() * 24 * 2
    cells = rows.drop_duplicates(["region", "year", "is_after", "local_hour"]).groupby("year").size()
    full = cells.index[cells == needed]
    if event_year not in full or len(full) < 2:
        raise ValueError(f"{event_year} or every other year lacks a region, hour or period the estimate needs")


def estimate_effect(window: pd.DataFrame, treated: tuple[str, ...] = TREATED, comparison: str = COMPARISON,
                    event_year: int = 2026) -> Effect:
    """Fit the triple difference in ANALYSIS_PLAN.md and turn its hourly effects into percentages.

    Every big term in the plan is "x hour", so each hour has its own small design, and only the shared terms tie the
    hours together. Removing the hourly design from both sides first gives the same answer as one regression with
    about 2,600 columns (Frisch-Waugh-Lovell). That design is the same on every day of a region, year and period, so
    it can be fitted to their averages, weighted by the number of days.
    """
    rows = window[window["region"].isin([*treated, comparison])].reset_index(drop=True)
    if missing := {*treated, comparison} - set(rows["region"]):
        raise ValueError(f"no rows for {sorted(missing)}")
    require_cells(rows, event_year)
    log_load, shared = np.log(rows["load_mw"].to_numpy()), shared_terms(rows)

    both = pd.DataFrame(np.column_stack([log_load, shared]))
    cells = both.groupby([rows[c] for c in ("local_hour", "region", "year", "is_after")])
    means, days = cells.mean(), cells.size()
    fitted, solvers = [], {}
    for hour, mean in means.groupby(level="local_hour"):
        region, year, after = (mean.index.get_level_values(c) for c in ("region", "year", "is_after"))
        effects = np.column_stack([(region == t) & (year == event_year) & after.astype(bool) for t in treated])
        design = np.hstack([effects, dummies(region, year), dummies(region, after), dummies(year, after)])
        root = np.sqrt(days[mean.index].to_numpy())
        # The dummies overlap, so the rank is short; a cutoff well above rounding error keeps that harmless.
        solve = np.linalg.pinv(design * root[:, None], rcond=1e-10) * root
        fitted.append(pd.DataFrame(design @ solve @ mean.to_numpy(), mean.index))
        solvers[hour] = solve[:len(treated)]
    cell_of_row = cells.ngroup().to_numpy()  # groupby sorts, so this is the position in means
    left_over = both.to_numpy() - pd.concat(fitted).to_numpy()[cell_of_row]
    slopes = np.linalg.lstsq(left_over[:, 1:], left_over[:, 0])[0]
    adjusted = means[0] - means.iloc[:, 1:].to_numpy() @ slopes
    hourly = pd.DataFrame([
        {"region": t, "local_hour": hour, "pct": 100 * np.expm1(effect)}
        for hour, solve in solvers.items()
        for t, effect in zip(treated, solve @ adjusted[hour].to_numpy(), strict=True)
    ]).sort_values(["region", "local_hour"], ignore_index=True)

    usual = rows[rows["is_after"] & rows["year"].ne(event_year)].groupby(["region", "local_hour"])["load_mw"].mean()
    by_region = pd.DataFrame([
        {"region": t, "daily_pct": np.average(hourly.loc[hourly["region"].eq(t), "pct"], weights=usual[t])}
        for t in treated
    ])
    return Effect(float(by_region["daily_pct"].mean()), by_region, hourly)


def fake_years(window, treated=TREATED, comparison=COMPARISON):
    """The estimate for each year in the table, pretending that year was the event."""
    rows = []
    for year in sorted(window["year"].unique()):
        fake = estimate_effect(window, treated, comparison, year)
        rows.append({"year": year, "daily_pct": fake.daily_pct, "max_abs_hourly_pct": fake.hourly["pct"].abs().max()})
    return pd.DataFrame(rows)


def fake_date_test(window: pd.DataFrame, treated: tuple[str, ...] = TREATED, comparison: str = COMPARISON,
                   event_year: int = 2026) -> FakeDates:
    """Pretend each other year was the event, with the real event year left out, and compare."""
    real = estimate_effect(window, treated, comparison, event_year).daily_pct
    placebos = fake_years(window[window["year"].ne(event_year)], treated, comparison)
    sizes = placebos["daily_pct"].abs()
    reach = np.percentile(sizes, 90)
    p_value = (1 + (sizes >= abs(real)).sum()) / (1 + len(sizes))
    return FakeDates(placebos, float(p_value), float(real - reach), float(real + reach))
