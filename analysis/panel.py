"""Read the marts. Anything after 31 October 2026 stays sealed until the final run."""
import hashlib
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PANEL = ROOT / "data" / "marts" / "mart_analysis_panel.parquet"
LOAD_HOURS = ROOT / "data" / "marts" / "fct_load_hour.parquet"
WEATHER_HOURS = ROOT / "data" / "marts" / "dim_weather.parquet"

EVENT_YEAR = 2026
LAST_OPEN_DAY = date(2026, 10, 31)
PRIMARY_DAYS = 28
KEY = ["region", "local_date", "local_hour"]
WEATHER = ["heating_degrees_24h", "cooling_degrees_24h"]
# What the model gets. The mart's sunrise, sunset and is_treated_province columns are left behind:
# daylight must not be a control, and which province counts as treated changes from check to check.
MODEL_COLUMNS = ["region", "year", "local_date", "days_from_change", "is_after", "local_hour", "load_mw",
                 *WEATHER, "weekday", "is_holiday"]


class SealedDataError(RuntimeError):
    """Rows after 31 October 2026 turned up where they aren't allowed."""


def require_sealed(rows):
    if (pd.to_datetime(rows["local_date"]) > pd.Timestamp(LAST_OPEN_DAY)).any():
        raise SealedDataError(f"rows after {LAST_OPEN_DAY} are sealed until the final run")
    return rows


def read_mart(path, columns, unseal=False):
    """Filter while reading, so sealed demand never reaches memory. Only the literal True unseals."""
    filters = None if unseal is True else [("local_date", "<=", LAST_OPEN_DAY)]
    rows = pd.read_parquet(path, columns=columns, filters=filters)
    rows["local_date"] = pd.to_datetime(rows["local_date"])
    return rows if unseal is True else require_sealed(rows)


def check_panel(panel):
    """Stop on anything that would bias the model quietly."""
    if panel.empty:
        raise ValueError("the panel has no rows")
    if panel.duplicated(KEY).any():
        raise ValueError("two rows share a region, date and hour")
    if not (panel["load_mw"] > 0).all():
        raise ValueError("load must be a number above zero, because the model takes its log")
    if (panel["days_from_change"] == 0).any():
        raise ValueError("date zero must be left out")
    if not panel["local_hour"].between(0, 23).all():
        raise ValueError("local_hour must be 0 to 23")
    return panel


def load_panel(path=PANEL, unseal=False):
    return check_panel(read_mart(path, [*MODEL_COLUMNS, "price_cad_mwh"], unseal))


def _model_rows(panel):
    # A few hours a year have no weather (docs/DATA_SOURCES.md); the model can't use them.
    return panel.dropna(subset=WEATHER)[MODEL_COLUMNS].reset_index(drop=True)


def study_window(panel, last_day=PRIMARY_DAYS):
    """The 28 days before date zero and the days after it, up to last_day, in every year alike."""
    return _model_rows(panel[panel["days_from_change"].between(-28, last_day)])


def pre_check_window(panel):
    """Days -56 to -29 against -28 to -1. No clock changed in between, so any "effect" is a warning."""
    early = panel[panel["days_from_change"].between(-56, -1)]
    return _model_rows(early.assign(is_after=early["days_from_change"] >= -28))


def require_complete(panel, regions, event_year=EVENT_YEAR, last_day=PRIMARY_DAYS):
    """The event year needs all 24 hours of every day, or a half-arrived window would look like a result.

    Counted on the rows the model keeps, because hours without weather are dropped on the way there.
    """
    rows = study_window(panel, last_day)
    rows = rows[rows["year"].eq(event_year)]
    expected = (28 + last_day) * 24
    for region in regions:
        found = int(rows["region"].eq(region).sum())
        if found != expected:
            raise ValueError(f"{region} has {found} of {expected} usable hours in the {event_year} window")


def data_version(*paths):
    return ", ".join(f"{Path(p).name} sha256 {hashlib.sha256(Path(p).read_bytes()).hexdigest()[:12]}" for p in paths)
