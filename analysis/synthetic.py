"""Made-up panels with a known effect. Nothing here is a measurement of any real place."""
from datetime import date, timedelta

import numpy as np
import pandas as pd

LABEL = "SYNTHETIC DATA - NOT A RESULT"
START = {"QC": 2019}
BASE_MW = {"BC": 7000, "AB": 9000, "ON_EX_NW": 15000, "QC": 20000}


def date_zero(year):
    """First Sunday in November."""
    first = date(year, 11, 1)
    return first + timedelta(days=(6 - first.weekday()) % 7)


def make_panel(effects=None, regions=("BC", "AB", "ON_EX_NW", "QC"), years=range(2007, 2027), event_year=2026,
               last_day=28, wiggle=0.0, noise=0.01, seed=0):
    """A panel shaped like mart_analysis_panel.

    effects: {region: one number or 24 numbers}, in log points, added after date zero in event_year.
    wiggle: size of a random November shift for each region and year. Real provinces have these, and they are
            why the plan judges 2026 against fake years, not against default standard errors.
    """
    rng = np.random.default_rng(seed)
    hours, days = np.arange(24), np.array([d for d in range(-56, last_day + 1) if d != 0])
    after = days > 0
    common = {y: rng.normal(0, 0.02, 24) for y in years}  # an odd November that every region shares
    parts = []
    for region in regions:
        shape = 0.15 * np.sin((hours - 9 + rng.normal()) * np.pi / 12)
        season = 0.03 + 0.03 * np.cos((hours - 18) * np.pi / 12) + rng.normal(0, 0.005, 24)
        weather_slope = rng.uniform(0.004, 0.010)
        weekend = rng.uniform(0.03, 0.08)
        for year in years:
            if year < START.get(region, 0):
                continue
            zero = date_zero(year)
            dates = [zero + timedelta(days=int(d)) for d in days]
            weekday = np.array([d.isoweekday() for d in dates])
            holiday = np.array([(d.month, d.day) == (11, 11) and region in ("BC", "AB")
                                or d.month == 10 and d.isoweekday() == 1 and 8 <= d.day <= 14 for d in dates])
            temperature = 9 - 0.15 * days + rng.normal(0, 3, len(days))
            heating, cooling = np.maximum(18 - temperature, 0), np.maximum(temperature - 18, 0)
            level = np.log(BASE_MW.get(region, 3000)) + shape + rng.normal(0, 0.03) + rng.normal(0, 0.01, 24)
            by_day = (weather_slope * heating + 0.01 * cooling - weekend * (weekday >= 6) - 0.05 * holiday
                      + rng.normal(0, noise, len(days)))
            moved = season + common[year] + rng.normal(0, wiggle)
            if year == event_year:
                moved = moved + np.broadcast_to((effects or {}).get(region, 0.0), 24)
            log_load = level + by_day[:, None] + after[:, None] * moved + rng.normal(0, noise, (len(days), 24))
            n = len(days)
            parts.append(pd.DataFrame({
                "region": region, "year": year, "local_date": np.repeat(pd.to_datetime(dates), 24),
                "days_from_change": np.repeat(days, 24), "is_after": np.repeat(after, 24),
                "local_hour": np.tile(hours, n), "load_mw": np.exp(log_load).ravel(),
                "heating_degrees_24h": np.repeat(heating, 24), "cooling_degrees_24h": np.repeat(cooling, 24),
                "weekday": np.repeat(weekday, 24), "is_holiday": np.repeat(holiday, 24),
                "price_cad_mwh": rng.lognormal(4, 0.8, n * 24) if region == "AB" else np.nan,
            }))
    return pd.concat(parts, ignore_index=True)
