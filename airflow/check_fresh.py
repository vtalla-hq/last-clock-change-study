"""Fail if any source has stopped moving. Reads region names and timestamps only, never demand.

    uv run python airflow/check_fresh.py
"""
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

STAGED = Path(os.environ.get("STAGED_DIR") or Path(__file__).resolve().parents[1] / "data" / "staged")

# Oldest acceptable newest hour, in hours. Judgement, set well above the lag seen on
# 26 Dec 2026: AB and QC 2, weather 5, Ontario 29, BC 51 (BC Hydro skips weekends and holidays).
LIMITS = {
    "load": ("region", "hour_start_utc", {"BC": 168, "AB": 48, "ON": 72, "QC": 48,
                                          "ON_NORTHWEST": 72}),  # all Ontario zones share one file
    "price": ("region", "hour_start_utc", {"AB": 48}),
    "weather": ("region", "hour_utc", {"BC": 72, "AB": 72, "ON": 72, "QC": 72}),
}


def stale(staged, now):
    """One line for each series that is too old or missing."""
    for table, (key, hour, limits) in LIMITS.items():
        newest = pd.read_parquet(staged / f"{table}.parquet", columns=[key, hour]).groupby(key)[hour].max()
        for name, limit in limits.items():
            if name not in newest:
                yield f"{table} {name}: no rows"
            elif (age := (now - newest[name]) / pd.Timedelta(hours=1)) > limit:
                yield f"{table} {name}: newest hour {newest[name]} is {age:.0f} h old, limit {limit}"


if __name__ == "__main__":
    problems = list(stale(STAGED, datetime.now(UTC).replace(tzinfo=None)))
    print("\n".join(problems) or "every source is fresh")
    sys.exit(bool(problems))
