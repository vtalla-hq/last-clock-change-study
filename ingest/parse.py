"""Turn every raw file version into tidy hourly tables. Columns: docs/CONTRACT.md.

    uv run python ingest/parse.py    # data/raw -> data/staged/*.parquet, then prints the gaps

An hour is named by its start, in UTC. A label this file doesn't expect is an error, never a guess.
"""
import csv
import importlib.resources
import os
import sys
from datetime import UTC, datetime, timedelta
from functools import cache
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import tzdata
import xlrd

ROOT = Path(__file__).resolve().parents[1]
RAW = Path(os.environ.get("RAW_DIR") or ROOT / "data" / "raw")
STAGED = Path(os.environ.get("STAGED_DIR") or ROOT / "data" / "staged")

# BC's and Alberta's 2026 rules are in 2026e; older data would silently move their winter by an hour
if tzdata.IANA_VERSION < "2026e":
    raise RuntimeError(f"tzdata {tzdata.IANA_VERSION} is too old, need 2026e or newer")


@cache
def zone(name):
    """From the tzdata package. ZoneInfo(name) would prefer the system's copy, often older."""
    with importlib.resources.files("tzdata").joinpath("zoneinfo", *name.split("/")).open("rb") as f:
        return ZoneInfo.from_file(f, key=name)


BC, AB, QC = "America/Vancouver", "America/Edmonton", "America/Toronto"  # Quebec keeps Toronto's clock
HOUR = pd.Timedelta(hours=1)


# ---- hour-ending local labels (BC Hydro, AESO)

@cache
def local_day(day, tz):
    """Start of a local day in UTC, and how many hours it has."""
    start, end = (datetime(d.year, d.month, d.day, tzinfo=zone(tz)).astimezone(UTC).replace(tzinfo=None)
                  for d in (day, day + timedelta(days=1)))
    return start, round((end - start) / timedelta(hours=1))


def hour_index(label, hours, repeated=False):
    """Hours since local midnight at which the hour ending at `label` starts."""
    n, repeated = int(label.rstrip("*")), repeated or label.endswith("*")
    if not 1 <= n <= 24 or (repeated and (hours, n) != (25, 2)):
        raise ValueError(f"hour {label!r} makes no sense in a {hours}-hour day")
    if hours == 25:
        return n - 1 + (repeated or n > 2)
    if hours == 23:  # the second hour is printed as 2 (old clock) or 3 (new clock)
        return n - 1 - (n > 2)
    return n - 1


def hour_ending_to_utc(rows, tz):
    """rows: (date, label) in file order. A plain second "2" is the repeated hour, like "2*"."""
    seen, used, out = set(), set(), []
    for day, label in rows:
        start, hours = local_day(day, tz)
        t = start + timedelta(hours=hour_index(label, hours, (day, label) in seen))
        if t in used:
            raise ValueError(f"two rows for the same hour: {day} {label}")
        seen.add((day, label))
        used.add(t)
        out.append(t)
    return out


def table(region, starts, labels, loads):
    starts = pd.to_datetime(pd.Series(starts)).astype("datetime64[us]")
    return pd.DataFrame({"region": region, "hour_start_utc": starts,
                         "local_label": pd.Series(labels, dtype="str"), "load_mw": pd.Series(loads, dtype="float64")})


# ---- one reader per source

def read_bch(path):
    """Header rows and date cells differ by year (2020 mixes real dates and text), so find data rows by content."""
    sheet = xlrd.open_workbook(path).sheet_by_index(0)
    rows, loads = [], []
    for i in range(sheet.nrows):
        when, hour, load = sheet.row(i)[:3]
        if when.ctype == xlrd.XL_CELL_DATE:
            day = xlrd.xldate_as_datetime(when.value, sheet.book.datemode).date()
        else:
            try:
                day = datetime.strptime(str(when.value).strip(), "%m/%d/%Y").date()
            except ValueError:
                if load.ctype == xlrd.XL_CELL_NUMBER:
                    raise
                continue  # title or header
        if load.value in ("", 0):  # the hour skipped in spring gets a 0 or blank row in most years
            continue
        label = hour.value if isinstance(hour.value, str) else f"{hour.value:g}"
        rows.append((day, label.strip()))
        loads.append(float(load.value))
    return table("BC", hour_ending_to_utc(rows, BC), [f"{d:%m/%d/%Y} {h}" for d, h in rows], loads)


def read_aeso(path):
    """Load and price. Hours that haven't happened yet are listed with "-" or nothing."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = [r for r in csv.reader(f) if len(r) == 4 and r[0][:1].isdigit()]
    keys = [(datetime.strptime(r[0][:10], "%m/%d/%Y").date(), r[0][11:]) for r in rows]
    value = lambda s: None if s.strip() in ("", "-") else float(s.replace(",", ""))  # noqa: E731
    out = table("AB", hour_ending_to_utc(keys, AB), [r[0] for r in rows], [value(r[3]) for r in rows])
    return out.assign(price_cad_mwh=pd.Series([value(r[1]) for r in rows], dtype="float64"))


def read_ieso(path):
    """Demand or zonal file. 24 rows every day of the year: hour ending, Eastern Standard Time always."""
    raw = pd.read_csv(path, comment="\\", thousands=",")
    starts = pd.to_datetime(raw["Date"].str.replace("/", "-"), format="%Y-%m-%d") + (raw["Hour"] - 1 + 5) * HOUR
    if not raw["Hour"].between(1, 24).all() or starts.duplicated().any():
        raise ValueError(f"unexpected hours in {path}")
    labels = raw["Date"] + " " + raw["Hour"].astype(str)
    if "Zone Total" not in raw:
        return table("ON", starts, labels, raw["Ontario Demand"])
    zones = list(raw.columns[raw.columns.get_loc("Ontario Demand") + 1:raw.columns.get_loc("Zone Total")])
    ok = (raw[zones] != 0).any(axis=1)  # every zone 0 at once means no data
    return pd.concat([table(f"ON_{z.upper()}", starts[ok], labels[ok], raw.loc[ok, z]) for z in zones])


def read_hq_history(path):
    """Labels are hour ENDS (evidence in docs/DATA_SOURCES.md), and two kinds are repeated."""
    raw = pd.read_csv(path, sep=";", encoding="utf-8-sig")
    raw.columns = ["label", "load"]
    raw["end"] = pd.to_datetime(raw["label"], utc=True)
    twice = raw["end"].duplicated(keep=False)
    drop = pd.Series(False, index=raw.index)
    once = raw[~twice].set_index("end")["load"]
    for end, pair in raw[twice].groupby("end"):
        if local_day(end.tz_convert(zone(QC)).date(), QC)[1] == 25:
            drop[pair.index] = True  # both 01:00s of the fall change carry one stamp; which is which isn't recorded
        else:  # 2023-01-01 00:00: one row is 2022-01-01's, misdated. Keep the one that fits its neighbours.
            nearby = (once[end - HOUR] + once[end + HOUR]) / 2
            drop[pair.index.difference([(pair["load"] - nearby).abs().idxmin()])] = True
    raw = raw[~drop].dropna(subset=["load"])
    return table("QC", raw["end"].dt.tz_localize(None) - HOUR, raw["label"], raw["load"])


def quarter_hours(times, loads, labels):
    """Hourly means of 15-minute readings. Extra off-grid readings share their quarter's weight."""
    raw = pd.DataFrame({"t": times, "load": loads, "label": labels}).dropna().sort_values("t")
    q = raw.groupby(raw["t"].dt.floor("15min")).agg(load=("load", "mean"), label=("label", "first"))
    h = q.groupby(q.index.floor("h")).agg(load=("load", "mean"), n=("load", "size"), label=("label", "first"))
    # 3 of 4 quarters is enough, except in the file's last hour, which may still be filling up
    h = h[(h["n"] == 4) | ((h["n"] == 3) & (h.index != h.index.max()))]
    return table("QC", h.index, h["label"].to_numpy(), h["load"].to_numpy())


def read_hfed(path):
    raw = pd.read_csv(path)
    raw = raw[raw["ENERGY_FLOWS"] == "DEMAND"]
    return quarter_hours(pd.to_datetime(raw["TIME_PERIOD"]), raw["OBS_VALUE"], raw["TIME_PERIOD"])


def read_hq_live(path):
    raw = pd.read_csv(path, sep=";", encoding="utf-8-sig")
    raw.columns = ["label", "load"]
    return quarter_hours(pd.to_datetime(raw["label"], utc=True).dt.tz_localize(None), raw["load"], raw["label"])


def read_eccc(path):
    """UTC_DATE only: LOCAL_DATE's offset changed by an hour in BC and Alberta on 1 Nov 2026."""
    raw = pd.read_csv(path, dtype={"CLIMATE_IDENTIFIER": str},
                      usecols=["CLIMATE_IDENTIFIER", "UTC_DATE", "TEMP", "DEW_POINT_TEMP"])
    hour = pd.to_datetime(raw["UTC_DATE"]).astype("datetime64[us]")
    out = pd.DataFrame({"climate_id": raw["CLIMATE_IDENTIFIER"], "hour_utc": hour,
                        "temp_c": raw["TEMP"].astype("float64"),
                        "dew_point_c": raw["DEW_POINT_TEMP"].astype("float64")})
    return out[(hour.dt.minute == 0) & out["temp_c"].notna()]  # 4 readings in 20 years are off the hour


# hq_live_official is left out: it is the same feed as hq_live_15min, but in ambiguous local time
SOURCES = {"bch_current_hourly": ("bch_current", read_bch), "bch_": ("bch_yearly", read_bch),
           "aeso_": ("aeso", read_aeso), "ieso_demand_": ("ieso_demand", read_ieso),
           "ieso_zonal_": ("ieso_zonal", read_ieso),
           "hq_history": ("hq_history", read_hq_history), "hfed_qc_": ("hfed", read_hfed),
           "hq_live_15min": ("hq_live", read_hq_live), "eccc_": ("eccc", read_eccc)}


# ---- putting versions together

def versions(raw):
    """Every saved file in the manifest: (source, name, reader, provenance columns)."""
    with open(raw / "manifest.csv", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["result"] != "new" or r["name"] == "hq_live_official":
                continue
            source, reader = next(v for k, v in SOURCES.items() if r["name"].startswith(k))
            fetched = datetime.fromisoformat(r["fetched_at_utc"]).astimezone(UTC).replace(tzinfo=None)
            yield source, r["name"], reader, dict(fetched_at_utc=fetched, raw_path=r["path"], raw_sha256=r["sha256"])


def one_per_fetch(df, key, value):
    """Files overlap (AESO's recent and yearly, ECCC's years), so one run can fetch an hour twice."""
    key = [*key, "fetched_at_utc"]
    if (df.groupby(key)[value].nunique() > 1).any():
        raise ValueError(f"files fetched together disagree on {value}")
    return df.drop_duplicates(key)


def build(raw=RAW):
    load, weather = [], []
    for source, name, reader, provenance in versions(raw):
        df = reader(raw / provenance["raw_path"]).assign(source=source, **provenance)
        if source == "eccc":
            place = "_".join(name.split("_")[1:3])
            weather.append(df.assign(station=place, region=place[:2].upper()))
            continue
        df = df.dropna(subset=["load_mw"])
        if (df["hour_start_utc"] >= df["fetched_at_utc"]).any():
            raise ValueError(f"{provenance['raw_path']} has load for hours after it was fetched: labels misread?")
        load.append(df[df["hour_start_utc"] + HOUR <= df["fetched_at_utc"]])
    load, weather = pd.concat(load, ignore_index=True), pd.concat(weather, ignore_index=True)
    price = load[(load["source"] == "aeso") & load["price_cad_mwh"].notna()]

    load = one_per_fetch(load, ["source", "region", "hour_start_utc"], "load_mw")
    price = one_per_fetch(price, ["region", "hour_start_utc"], "price_cad_mwh")
    weather = one_per_fetch(weather, ["climate_id", "hour_utc"], "temp_c")
    # Around each renumbering both ids report for a while. Prefer the current one.
    from download import STATIONS
    current = weather["climate_id"] == weather["station"].map(STATIONS)
    covered = pd.MultiIndex.from_frame(weather.loc[current, ["station", "hour_utc"]])
    weather = weather[current | ~pd.MultiIndex.from_frame(weather[["station", "hour_utc"]]).isin(covered)]

    end = ["fetched_at_utc", "raw_path", "raw_sha256"]
    return {"load": load[["source", "region", "hour_start_utc", "local_label", "load_mw", *end]],
            "price": price[["region", "hour_start_utc", "price_cad_mwh", *end]],
            "weather": weather[["station", "climate_id", "region", "hour_utc", "temp_c", "dew_point_c", *end]]}


def gaps(hours, first=None, last=None):
    """Missing hours as (start, how many in a row)."""
    hours = pd.DatetimeIndex(hours).unique()
    missing = pd.date_range(first or hours.min(), last or hours.max(), freq="h").difference(hours).to_series()
    runs = missing.groupby((missing.diff() != HOUR).cumsum())
    return [(r.iloc[0], len(r)) for _, r in runs]


def main():
    tables = build()
    STAGED.mkdir(parents=True, exist_ok=True)
    for name, df in tables.items():
        part = STAGED / f"{name}.part"
        df.to_parquet(part, index=False)
        part.replace(STAGED / f"{name}.parquet")
        print(f"{name}: {len(df):,} rows")
    print("\nMissing hours from 2007 on, by region")
    for (region, ), df in tables["load"].groupby(["region"]):
        found = gaps(df["hour_start_utc"], first=max(pd.Timestamp("2007-01-02"), df["hour_start_utc"].min()))
        longest = ", ".join(f"{t:%Y-%m-%d %H}h x{n}" for t, n in sorted(found, key=lambda g: -g[1])[:6])
        last = df["hour_start_utc"].max()
        print(f"{region:13} to {last:%Y-%m-%d %H}h  {sum(n for _, n in found):4} in {len(found)} runs  {longest}")


if __name__ == "__main__":
    sys.exit(main())
