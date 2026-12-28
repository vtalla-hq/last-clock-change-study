"""Run the analysis from the repo root:

    uv run --group analysis python -m analysis.run past             # checks on past years; works now
    uv run --group analysis python -m analysis.run demo             # made-up tables for the dashboard
    uv run --group analysis python -m analysis.run final --unseal   # opens the sealed data; once, after review
"""
import argparse

import numpy as np
import pandas as pd

from analysis import main_effect, synthetic
from analysis.checks import QUEBEC_FROM, attempt, run_checks, yearly_gap
from analysis.panel import (
    EVENT_YEAR,
    LOAD_HOURS,
    PANEL,
    PRIMARY_DAYS,
    ROOT,
    WEATHER_HOURS,
    data_version,
    load_panel,
    pre_check_window,
    require_complete,
    study_window,
)
from analysis.results import append_result, markdown_table, save_tables, verdict
from analysis.synthetic_control import DONORS, load_hours, synthetic_control

NAMES = {"BC": "BC", "AB": "Alberta", "ON_EX_NW": "Ontario without Northwest"}


def past():
    """Only rows up to the 2025 season. None of this estimates the effect of the 2026 change."""
    panel = load_panel()
    panel = panel[panel["year"] < EVENT_YEAR]
    pairs = [("Days -28 to -1 against -56 to -29", pre_check_window(panel), "BC", "ON_EX_NW"),
             ("Days -28 to -1 against -56 to -29", pre_check_window(panel), "AB", "ON_EX_NW"),
             ("28 days after against 28 before", study_window(panel), "ON_EX_NW", "QC")]
    rows = []
    for periods, window, one, other in pairs:
        gap = yearly_gap(window, one, other)["gap_pct"]
        rows.append({"periods": periods, "pair": f"{one} minus {other}", "years": len(gap), "mean %": gap.mean(),
                     "sd": gap.std(), "lowest %": gap.min(), "highest %": gap.max()})
    window = study_window(panel)
    sizes = []
    for name, table, arguments in (
            ("The main estimate", window, {}),
            ("Provinces moved together before the change", pre_check_window(panel), {}),
            ("Fake treatment: Ontario against Quebec", window[window["year"] >= QUEBEC_FROM],
             {"treated": ("ON_EX_NW",), "comparison": "QC"})):
        fakes = main_effect.fake_years(table, **arguments)["daily_pct"]
        sizes.append({"estimate": name, "years": len(fakes), "mean %": fakes.mean(), "lowest %": fakes.min(),
                      "highest %": fakes.max(), "90th percentile of size, %": np.percentile(fakes.abs(), 90)})
    hours = load_hours()
    controls = [(r, synthetic_control(hours, r, event_year=2025)) for r in main_effect.TREATED]
    blend = pd.DataFrame([{"region": r, "miss before, %": c.pre_rmse_pct, "gap after, %": c.pct,
                           "weights": weights_text(c.weights)} for r, c in controls])
    append_result("Past years only: do the checks run on real data?", "python -m analysis.run past",
                  data_version(PANEL, LOAD_HOURS, WEATHER_HOURS),
                  ["No 2026 rows were used. The first table is a raw comparison with no weather or calendar terms.", "",
                   *markdown_table(pd.DataFrame(rows)), "",
                   "The main model with each past year in turn as the fake event, to read the 2026 numbers against:", "",
                   *markdown_table(pd.DataFrame(sizes)), "",
                   "Synthetic control for 2025, adjusted for heating degrees. Both provinces changed clocks, so the "
                   "gap after should be near 0. Its size shows how far off this method can be:", "",
                   *markdown_table(blend)])


def weights_text(weights):
    return ", ".join(f"{name} {w:.2f}" for name, w in weights.sort_values(ascending=False).items() if w >= 0.005)


def check_model(estimate, fake_dates):
    """Refuse to unseal for code that can't find an effect we planted. Uses made-up data only."""
    window = study_window(synthetic.make_panel({"BC": -0.02, "AB": 0.03}, wiggle=0.002))
    try:
        found = estimate(window)
        test = fake_dates(window)
    except NotImplementedError as error:
        raise SystemExit(f"Not ready, nothing was unsealed. {error}") from None
    by_region = found.by_region.set_index("region")["daily_pct"]
    if abs(by_region["BC"] + 2) > 1 or abs(by_region["AB"] - 3) > 1 or len(test.placebos) != 19:
        raise SystemExit("Not ready, nothing was unsealed. The code misses an effect planted in made-up data; "
                         "run tests/analysis/test_main_effect.py")


def day_profile(window):
    """Average day before and after, in 2026 and in earlier years."""
    rows = window[window["region"].isin(list(NAMES))]
    rows = rows.assign(years=np.where(rows["year"] == EVENT_YEAR, str(EVENT_YEAR), "Earlier years"),
                       period=np.where(rows["is_after"], "After", "Before"))
    return rows.groupby(["region", "years", "period", "local_hour"], as_index=False)["load_mw"].mean()


def result_tables(panel, hours, estimate, fake_dates, last_day=PRIMARY_DAYS):
    window = study_window(panel, last_day)
    effect, test = estimate(window), fake_dates(window)
    size = test.placebos["max_abs_hourly_pct"].max()
    headline = [{"scope": "Average of BC and Alberta", "daily_pct": effect.daily_pct, "low": test.low,
                 "high": test.high, "p_value": test.p_value,
                 "verdict": verdict(test.p_value, test.low, test.high, len(test.placebos))}]
    headline += [{"scope": NAMES[r.region], "daily_pct": r.daily_pct} for r in effect.by_region.itertuples()]
    controls = [attempt(r, lambda r=r: synthetic_control(hours, r, last_day=last_day)) for r in main_effect.TREATED]
    return {
        "headline": pd.DataFrame(headline),
        "hourly": effect.hourly.assign(largest_fake_year_pct=size),
        "profile": day_profile(window),
        "fake_years": test.placebos,
        "checks": run_checks(panel, estimate, last_day=last_day),
        "synthetic_control": pd.DataFrame([
            {"region": r, "pct": c.pct, "pre_rmse_pct": c.pre_rmse_pct, "weights": weights_text(c.weights)}
            if c else {"region": r, "pct": np.nan, "pre_rmse_pct": np.nan, "weights": ""} for r, c in controls]),
    }


def final(last_day):
    check_model(main_effect.estimate_effect, main_effect.fake_date_test)
    panel, hours = load_panel(unseal=True), load_hours(unseal=True)
    require_complete(panel, (*main_effect.TREATED, main_effect.COMPARISON), last_day=last_day)
    tables = result_tables(panel, hours, main_effect.estimate_effect, main_effect.fake_date_test, last_day)
    primary = last_day == PRIMARY_DAYS
    label = "Primary window" if primary else f"SECONDARY window, {last_day} days: does not decide the result"
    version = data_version(PANEL, LOAD_HOURS, WEATHER_HOURS)
    save_tables(tables, ROOT / "data" / ("results" if primary else f"results_{last_day}_days"), f"{label}; {version}")
    lines = [f"**{label}.**", ""]
    for name in ("headline", "hourly", "fake_years", "checks", "synthetic_control"):
        lines += [f"### {name}", "", *markdown_table(tables[name]), ""]
    append_result(f"Effect of staying on daylight time, 2026: {label}",
                  f"python -m analysis.run final --unseal --last-day {last_day}", version, lines)


def demo():
    """Fill every table with made-up numbers. The stand-ins below return invented answers; they estimate nothing."""
    rng = np.random.default_rng(1)
    planted = {r: c * np.sin((np.arange(24) - 12) * np.pi / 12) for r, c in (("BC", 2.0), ("AB", -3.0))}

    def invented_effect(window, treated=main_effect.TREATED, comparison=main_effect.COMPARISON, event_year=EVENT_YEAR):
        by_region = pd.DataFrame({"region": treated, "daily_pct": rng.normal(0, 0.5, len(treated))})
        hourly = pd.concat([pd.DataFrame({"region": r, "local_hour": range(24), "pct": planted.get(r, 0.0)})
                            for r in treated])
        return main_effect.Effect(by_region["daily_pct"].mean(), by_region, hourly)

    def invented_fake_dates(window, **_):
        years = pd.DataFrame({"year": range(2007, 2026), "daily_pct": rng.normal(0, 0.9, 19),
                              "max_abs_hourly_pct": rng.uniform(1, 2.5, 19)})
        return main_effect.FakeDates(years, 0.5, -1.6, 1.4)

    hours = synthetic.make_panel(regions=("BC", "AB", *DONORS), years=range(QUEBEC_FROM, 2027), seed=2)
    tables = result_tables(synthetic.make_panel(seed=3), hours, invented_effect, invented_fake_dates)
    save_tables(tables, ROOT / "data" / "results_synthetic", synthetic.LABEL)
    print("wrote data/results_synthetic")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=["past", "demo", "final"])
    parser.add_argument("--unseal", action="store_true", help="read demand after 31 October 2026")
    parser.add_argument("--last-day", type=int, default=PRIMARY_DAYS, help="days after the change; 28 is primary")
    options = parser.parse_args(argv)
    if options.step != "final":
        {"past": past, "demo": demo}[options.step]()
    elif not options.unseal:
        parser.error("final reads sealed data, so it needs --unseal")
    else:
        final(options.last_day)


if __name__ == "__main__":
    main()
