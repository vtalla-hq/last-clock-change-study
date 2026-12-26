"""Clues about the true hour of a series that don't rely on its labels."""
import numpy as np
import pandas as pd

HOUR = pd.Timedelta(hours=1)
# Rough centre of each load
PLACES = {"BC": (49.25, -123.1), "AB": (52.3, -113.8), "ON_TORONTO": (43.7, -79.4), "QC": (45.8, -73.0)}


def solar(days, lat, lon):
    """Solar noon and sunset in UTC hours after midnight (NOAA's short formulas, good to a few minutes)."""
    g = 2 * np.pi / 365 * (days.day_of_year.to_numpy() - 0.5)
    equation = 229.18 * (0.000075 + 0.001868 * np.cos(g) - 0.032077 * np.sin(g)
                         - 0.014615 * np.cos(2 * g) - 0.040849 * np.sin(2 * g))
    tilt = (0.006918 - 0.399912 * np.cos(g) + 0.070257 * np.sin(g) - 0.006758 * np.cos(2 * g)
            + 0.000907 * np.sin(2 * g) - 0.002697 * np.cos(3 * g) + 0.00148 * np.sin(3 * g))
    noon = (720 - 4 * lon - equation) / 60
    lat = np.radians(lat)
    half_day = np.arccos(np.cos(np.radians(90.833)) / (np.cos(lat) * np.cos(tilt)) - np.tan(lat) * np.tan(tilt))
    return noon, noon + np.degrees(half_day) / 15


def dusk_ramp(load, place):
    """Each year's median gap, in hours, from sunset to the steepest evening rise, weekdays in December and January.

    Lights and dinner arrive together near dusk in midwinter, so this sits close to 0 in every province.
    """
    load = np.log(load.sort_index().asfreq("h"))
    days = pd.date_range(load.index.min().normalize() + pd.Timedelta(days=1), load.index.max().normalize())
    days = days[days.month.isin([12, 1]) & (days.day_of_week < 5)]
    _, sunset = solar(days, *PLACES[place])
    # The change between two hourly means belongs to the moment between them
    boundary = np.floor(sunset)[:, None] + np.arange(-4, 5)
    moments = days.to_numpy()[:, None] + (boundary * 3600).astype("timedelta64[s]")
    rise = load.diff().reindex(moments.ravel()).to_numpy().reshape(boundary.shape)
    weight = np.clip(rise, 0, None) ** 2
    gap = (weight * (boundary - sunset[:, None])).sum(axis=1) / weight.sum(axis=1)
    gap = pd.Series(gap, index=days).dropna()
    by_year = gap.groupby(gap.index.year)
    return by_year.median()[by_year.size() >= 8]


def morning_move(load, tz, change):
    """How far the weekday morning rise moves on the local clock across a clock change.

    People keep their hours, so about 0. Hours before the change and after it must both be right.
    """
    day = pd.Timedelta(days=1)
    load = load.sort_index()[change - 16 * day:change + 14 * day]
    if load.empty:
        return np.nan
    rise = np.log(load.asfreq("h")).diff().clip(lower=0) ** 2
    local = rise.index.tz_localize("UTC").tz_convert(tz)
    df = pd.DataFrame({"w": rise.to_numpy(), "h": local.hour, "day": local.tz_localize(None).normalize()})
    df = df[df["h"].between(3, 11) & (df["day"].dt.day_of_week < 5)].dropna()
    sums = df.assign(wh=df["w"] * df["h"]).groupby("day")[["w", "wh"]].sum()
    centre = sums["wh"] / sums["w"]
    before, after = centre[change - 14 * day:change - day], centre[change + day:change + 12 * day]
    return after.median() - before.median() if min(len(before), len(after)) > 5 else np.nan


def warmest(temp, lon):
    """Hours from solar noon to the peak of the daily temperature cycle, from its first harmonic."""
    swing = temp - temp.groupby(temp.index.normalize()).transform("mean")
    noon, _ = solar(temp.index, 0, lon)
    angle = (temp.index.hour - noon) * 2 * np.pi / 24
    return np.degrees(np.arctan2((swing * np.sin(angle)).sum(), (swing * np.cos(angle)).sum())) / 15
