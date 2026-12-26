"""OWNER BUILDS: the main estimate and the fake-date test. The guide is docs/OWNER_TASK.md.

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


def estimate_effect(window: pd.DataFrame, treated: tuple[str, ...] = TREATED, comparison: str = COMPARISON,
                    event_year: int = 2026) -> Effect:
    """Fit the triple difference in ANALYSIS_PLAN.md and turn its hourly effects into percentages."""
    raise NotImplementedError("OWNER BUILDS: see docs/OWNER_TASK.md, part 1")


def fake_date_test(window: pd.DataFrame, treated: tuple[str, ...] = TREATED, comparison: str = COMPARISON,
                   event_year: int = 2026) -> FakeDates:
    """Pretend each other year was the event, with the real event year left out, and compare."""
    raise NotImplementedError("OWNER BUILDS: see docs/OWNER_TASK.md, part 2")
