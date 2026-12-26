"""A second method: blend other regions so they track BC or Alberta before the change, then compare after it."""
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.optimize import nnls

from analysis.panel import EVENT_YEAR, LOAD_HOURS, PRIMARY_DAYS, WEATHER_HOURS, read_mart

DONORS = ("ON_NORTHEAST", "ON_OTTAWA", "ON_EAST", "ON_TORONTO", "ON_ESSA", "ON_BRUCE", "ON_SOUTHWEST", "ON_NIAGARA",
          "ON_WEST", "QC")  # never ON_NORTHWEST: part of it stopped changing clocks too
FIRST_YEAR = 2019  # Quebec's data starts here


@dataclass(frozen=True)
class SyntheticControl:
    pct: float  # average daily gap after the change, percent
    pre_rmse_pct: float  # typical daily miss before the change; a big one means don't trust pct
    weights: pd.Series


def load_hours(path=LOAD_HOURS, weather_path=WEATHER_HOURS, unseal=False):
    """Hourly load by region, with its province's heating degrees and the days from date zero."""
    rows = read_mart(path, ["region", "local_date", "hour_start_utc", "load_mw"], unseal)
    rows = rows[rows["region"].isin(["BC", "AB", *DONORS])]
    weather = pd.read_parquet(weather_path, columns=["region", "hour_utc", "heating_degrees_24h"])
    weather = weather.rename(columns={"region": "province", "hour_utc": "hour_start_utc"})
    rows = rows.assign(province=rows["region"].str[:2]).merge(weather, how="left", on=["province", "hour_start_utc"])
    year = rows["local_date"].dt.year - (rows["local_date"].dt.month <= 6)  # January belongs to the last November
    november = pd.to_datetime(year.astype(str) + "-11-01")
    zero = november + pd.to_timedelta((6 - november.dt.day_of_week) % 7, unit="D")
    return rows.assign(year=year, days_from_change=(rows["local_date"] - zero).dt.days)


def daily_means(hours, last_day=PRIMARY_DAYS):
    """Load and heating degrees as (year, day) rows by region. Days without all 24 hours of load are blank."""
    hours = hours[hours["days_from_change"].between(-56, last_day) & hours["days_from_change"].ne(0)]
    by_day = hours.groupby(["year", "days_from_change", "region"])
    load = by_day["load_mw"].mean().where(by_day["load_mw"].count() == 24)
    return load.unstack("region"), by_day["heating_degrees_24h"].mean().unstack("region")


def without_weather(logs, heating, event_year):
    """Remove each region's usual response to cold, learned from the years before the event."""
    def unusual(table):
        table = table.loc[:event_year - 1]
        table = table - table.groupby("days_from_change").transform("mean")
        return table - table.groupby("year").transform("mean")

    load, cold = unusual(logs), unusual(heating)
    slope = ((load * cold).sum() / (cold**2).sum()).fillna(0)  # 0/0 where the weather never varies
    return logs - heating * slope


def synthetic_control(hours, treated, event_year=EVENT_YEAR, donors=DONORS, last_day=PRIMARY_DAYS):
    daily, heating = (t.loc[FIRST_YEAR:event_year] for t in daily_means(hours, last_day))
    # A donor that is ever zero or negative over a day (Bruce could be) has no log, so it can't be used.
    donors = [d for d in donors if not (daily[d] <= 0).any()]
    logs = without_weather(np.log(daily[[treated, *donors]]), heating[[treated, *donors]], event_year)
    # Same day of other years: date zero is always a Sunday, so weekdays line up and the usual autumn rise cancels.
    past = logs.loc[:event_year - 1]
    same_day = past.groupby("days_from_change")
    usual = same_day.mean().where(same_day.count() == past.index.get_level_values("year").nunique())
    unusual = (logs.loc[event_year] - usual).dropna()
    before = unusual.loc[:-1]
    if len(before) < 28 or unusual.loc[1:].empty:
        raise ValueError(f"too few complete days around the {event_year} change")
    unusual = unusual - before.mean()
    before, after = unusual.loc[:-1], unusual.loc[1:]
    # Weights can't be negative and must add to 1; the heavy extra row enforces the sum.
    heavy = 1000.0
    weights, _ = nnls(np.vstack([before[donors], np.full(len(donors), heavy)]), np.append(before[treated], heavy))
    miss_before = before[treated] - before[donors] @ weights
    gap = after[treated] - after[donors] @ weights
    return SyntheticControl(100 * np.expm1(gap.mean()), 100 * float(np.sqrt((miss_before**2).mean())),
                            pd.Series(weights, index=donors, name="weight"))
