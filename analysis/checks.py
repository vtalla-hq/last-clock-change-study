"""The plan's checks. Most hand the main model a changed table, so none of them contains a second model."""
import numpy as np
import pandas as pd

from analysis.panel import EVENT_YEAR, PRIMARY_DAYS, pre_check_window, study_window

QUEBEC_FROM = 2019
PRICE_SHARE = 0.05


def yearly_gap(window, treated, comparison):
    """Past years only: how much more one region moved than the other, in percent, for each year.

    A raw comparison without weather or calendar terms. It shows how steady two places are together.
    """
    if (window["year"] >= EVENT_YEAR).any():
        raise ValueError(f"yearly_gap is for years before {EVENT_YEAR}")
    rows = window[window["region"].isin([treated, comparison])]
    # Hour averages first, so a missing hour doesn't tilt a period toward night or day.
    by_hour = np.log(rows["load_mw"]).groupby([rows[c] for c in ("region", "year", "is_after", "local_hour")]).mean()
    period = by_hour.groupby(["region", "year", "is_after"]).mean().unstack("is_after")
    moved = (period[True] - period[False]).unstack("region")
    gap = 100 * np.expm1((moved[treated] - moved[comparison]).dropna())
    return gap.rename("gap_pct").reset_index()


def drop_price_hours(panel, region="AB", share=PRICE_SHARE, last_day=PRIMARY_DAYS):
    """Leave out each year's dearest hours in one region, and the same clock hours everywhere else.

    The cut-off is set per year because one cut-off for all years would mostly delete the years with high prices.
    """
    panel = panel[panel["days_from_change"].between(-28, last_day)]
    prices = panel[panel["region"].eq(region)]
    if prices["price_cad_mwh"].isna().any():
        raise ValueError(f"{region} has hours without a price")
    cutoff = prices.groupby("year")["price_cad_mwh"].transform(lambda p: p.quantile(1 - share))
    dear = pd.MultiIndex.from_frame(prices.loc[prices["price_cad_mwh"] > cutoff, ["local_date", "local_hour"]])
    return panel[~pd.MultiIndex.from_frame(panel[["local_date", "local_hour"]]).isin(dear)]


def variants(panel, event_year=EVENT_YEAR, last_day=PRIMARY_DAYS):
    """Every check as (name, function that makes the table, extra arguments for estimate_effect)."""
    window = study_window(panel, last_day)
    yield "Provinces moved together before the change", lambda: pre_check_window(panel), {}
    recent = window[window["year"] >= QUEBEC_FROM]
    yield "Fake treatment: Ontario against Quebec", lambda: recent, {"treated": ("ON_EX_NW",), "comparison": "QC"}
    yield "Without 2020 and 2021", lambda: window[~window["year"].isin([2020, 2021])], {}
    for year in sorted(set(window["year"]) - {event_year}):
        yield f"Without {year}", lambda year=year: window[window["year"] != year], {}
    yield ("Alberta without its dearest 5% of hours",
           lambda: study_window(drop_price_hours(panel, last_day=last_day), last_day), {"treated": ("AB",)})


def attempt(name, work):
    """(name, answer), or (name with the reason, None). The seal opens once, so one failure can't lose the run."""
    try:
        return name, work()
    except Exception as error:
        return f"{name} (FAILED: {error})", None


def run_checks(panel, estimate, event_year=EVENT_YEAR, last_day=PRIMARY_DAYS):
    answers = [attempt(name, lambda t=table, a=arguments: estimate(t(), event_year=event_year, **a).daily_pct)
               for name, table, arguments in variants(panel, event_year, last_day)]
    return pd.DataFrame(answers, columns=["check", "daily_pct"]).astype({"daily_pct": float})
