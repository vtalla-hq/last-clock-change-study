"""The same checks on small samples and on the full data/staged, where they exist.

make_fixtures.py cuts the samples. They are never committed.

Rows from November 2026 on never reach a test with their load: see the `recent` fixture.
"""
import sys
from datetime import UTC, date, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parents[1] / "ingest")]
import clock  # noqa: E402
import parse as p  # noqa: E402

HOUR, CUTOFF = p.HOUR, pd.Timestamp("2026-10-31")
ZONE = {"BC": p.BC, "AB": p.AB}
STAGED = p.STAGED if (p.STAGED / "weather.parquet").exists() else None
SAMPLES = HERE / "fixtures"
needs_samples = pytest.mark.skipif(not (SAMPLES / "manifest.csv").exists(),
                                   reason="operators' files are not in git: run download.py, then make_fixtures.py")
needs_staged = pytest.mark.skipif(STAGED is None, reason="run ingest/parse.py first")


@pytest.fixture(scope="module", params=[pytest.param("samples", marks=needs_samples),
                                        pytest.param("full", marks=needs_staged)])
def tables(request):
    if request.param == "samples":
        t = p.build(SAMPLES)
    else:
        t = {n: pd.read_parquet(STAGED / f"{n}.parquet") for n in ("load", "price", "weather")}
    t["load"] = t["load"][t["load"]["hour_start_utc"] < CUTOFF]
    t["price"] = t["price"][t["price"]["hour_start_utc"] < CUTOFF]
    return t


@pytest.fixture(scope="module")
def recent():
    """November 2026 on: labels and times only."""
    load = pd.read_parquet(STAGED / "load.parquet", columns=["source", "region", "hour_start_utc", "local_label",
                                                             "fetched_at_utc"])
    return load[load["hour_start_utc"] >= pd.Timestamp("2026-11-01")]


def series(tables, region, source=None):
    df = tables["load"][tables["load"]["region"] == region]
    if source:
        df = df[df["source"] == source]
    return df.sort_values("fetched_at_utc").drop_duplicates("hour_start_utc", keep="last") \
        .set_index("hour_start_utc")["load_mw"].sort_index()


def moved(s, hours):
    return s.set_axis(s.index + hours * HOUR)


# ---- labels against physics and against each other

SOURCES = [("bch_yearly", "BC"), ("aeso", "AB"), ("ieso_zonal", "ON_TORONTO"), ("hq_history", "QC"), ("hfed", "QC")]


def on_time(gaps):
    """Right overall, and no single year out of step with the rest."""
    return abs(gaps.median()) < 0.5 and (gaps - gaps.median()).abs().max() < 0.5


@pytest.mark.parametrize("source, region", SOURCES)
def test_evening_rise_happens_at_dusk(tables, source, region):
    load = series(tables, region, source)
    assert on_time(clock.dusk_ramp(load, region))
    for wrong in (-1, 1):
        assert not on_time(clock.dusk_ramp(moved(load, wrong), region)), "a one-hour label error went unnoticed"


@pytest.mark.parametrize("source, region", [s for s in SOURCES if s[0] not in ("hfed", "hq_history")])
def test_one_bad_year_is_noticed(tables, source, region):
    gaps = clock.dusk_ramp(series(tables, region, source), region)
    if len(gaps) < 5:
        pytest.skip("samples cover one winter")
    for wrong in (-1, 1):
        bad = gaps.copy()
        bad.iloc[3] = clock.dusk_ramp(moved(series(tables, region, source), wrong), region).iloc[3]
        assert not on_time(bad)


def best_lag(a, b):
    a, b = a.asfreq("h").diff(), b.asfreq("h").diff()
    return max(range(-2, 3), key=lambda n: moved(b, n).corr(a))


def test_ontario_total_lines_up_with_its_zones(tables):
    zones = tables["load"][tables["load"]["source"] == "ieso_zonal"]
    by_year = zones.groupby("hour_start_utc")["load_mw"].sum()
    total = series(tables, "ON", "ieso_demand")
    for year in sorted(set(total.index.year) & set(by_year.index.year)):
        a, b = total[total.index.year == year], by_year[by_year.index.year == year]
        assert best_lag(a, b) == 0, year
        assert best_lag(moved(a, 1), b) == 1, year


def test_quebec_history_and_statcan_scrape_agree_where_they_meet(tables):
    """The only overlap: four hours on New Year's Eve 2025, on a steep fall. This is what shows labels are hour ends."""
    history, scrape = series(tables, "QC", "hq_history"), series(tables, "QC", "hfed")
    gap = {n: (moved(history, n) - scrape).dropna().abs().mean() for n in (-1, 0, 1)}
    assert len((history - scrape).dropna()) == 4
    assert gap[0] * 2 < min(gap[-1], gap[1])


@pytest.mark.parametrize("source, region", SOURCES)
def test_morning_keeps_its_local_hour_across_clock_changes(tables, source, region):
    """Midwinter dusk can't see an error in summer rows alone; this can."""
    load, tz = series(tables, region, source), p.zone(ZONE.get(region, p.QC))
    offset = load.index.tz_localize("UTC").tz_convert(tz).tz_localize(None) - load.index
    summer = offset == offset.max()
    winter_clock = pd.concat([load[~summer], moved(load[summer], 1)])
    winter_clock = winter_clock[~winter_clock.index.duplicated()]
    right, wrong = [], []
    for year in range(2007, 2027):
        for month, nth in ((3, 2), (11, 1)):
            first = pd.Timestamp(year, month, 1)
            change = first + pd.Timedelta(days=(6 - first.day_of_week) % 7 + 7 * (nth - 1))
            if change < CUTOFF:
                right.append(clock.morning_move(load, tz, change))
                wrong.append(clock.morning_move(winter_clock, tz, change))
    if np.isnan(right).all():
        pytest.skip("this sample has no clock change")
    assert np.nanmax(np.abs(right)) < 0.5
    assert np.nanmin(np.abs(wrong)) > 0.5


LONGITUDE = {"bc_vancouver": -123.18, "bc_victoria": -123.43, "bc_abbotsford": -122.36, "bc_kelowna": -119.38,
             "ab_calgary": -114.01, "ab_edmonton": -113.58, "on_toronto": -79.63, "on_ottawa": -75.67,
             "on_hamilton": -79.94, "on_london": -81.15, "qc_montreal": -73.74, "qc_quebec": -71.39}


def peaks(weather):
    warm = weather[weather["hour_utc"].dt.month.between(5, 9)].drop_duplicates(["climate_id", "hour_utc"])
    return {k: clock.warmest(g.set_index("hour_utc")["temp_c"], LONGITUDE[k[0]])
            for k, g in warm.groupby(["station", "climate_id"])}


def weather_on_time(peak):
    """Afternoon peak 2 to 3.5 solar hours after noon, and the same before and after a station was renumbered."""
    by_place = {}
    for (place, _), hours in peak.items():
        by_place.setdefault(place, []).append(hours)
    return abs(np.mean(list(peak.values())) - 2.7) < 0.5 and all(max(v) - min(v) < 0.5 for v in by_place.values())


def test_weather_peaks_in_the_afternoon(tables):
    weather = tables["weather"]
    peak = peaks(weather)
    assert all(len({cid for q, cid in peak if q == place}) == 2 for place, _ in peak)
    assert weather_on_time(peak)
    for wrong in (-1, 1):
        assert not weather_on_time({k: v + wrong for k, v in peak.items()})  # every station wrong
        one = weather["climate_id"] == next(iter(peak))[1]
        shifted = weather.assign(hour_utc=weather["hour_utc"].where(~one, weather["hour_utc"] + wrong * HOUR))
        assert not weather_on_time(peaks(shifted))


# ---- structure

def test_no_hour_twice_in_one_fetch(tables):
    assert not tables["load"].duplicated(["source", "region", "hour_start_utc", "fetched_at_utc"]).any()
    assert not tables["price"].duplicated(["region", "hour_start_utc", "fetched_at_utc"]).any()
    assert not tables["weather"].duplicated(["station", "hour_utc", "fetched_at_utc"]).any()


@pytest.mark.parametrize("region, day, hours", [
    ("BC", "2019-03-10", 23), ("BC", "2019-11-03", 25), ("BC", "2001-04-01", 23), ("BC", "2001-10-28", 25),
    ("BC", "2007-03-11", 23), ("BC", "2012-11-04", 25), ("BC", "2015-03-08", 23), ("BC", "2018-03-11", 23),
    ("BC", "2020-02-17", 24), ("BC", "2020-11-01", 25), ("BC", "2025-11-02", 25), ("AB", "2019-03-10", 23),
    ("AB", "2019-11-03", 25), ("ON", "2019-03-10", 23), ("ON", "2019-11-03", 25), ("QC", "2019-03-10", 23),
    ("QC", "2019-11-03", 23)])  # Quebec: 25 minus the two that can't be told apart
def test_local_days_have_the_right_hours(tables, region, day, hours):
    start, length = p.local_day(date.fromisoformat(day), ZONE.get(region, p.QC))
    found = series(tables, region)[start:pd.Timestamp(start) + (length - 1) * HOUR]
    assert len(found) == hours


EXPLAINED = {  # start (UTC) and length of every hole from 2007 on
    "BC": [], "AB": [],
    "ON": [("2025-05-01 05", 1)],  # absent from IESO's file on the day its new market opened
    "QC": [("2019-06-21 18", 41), ("2019-11-11 18", 4),  # blank at Hydro-Quebec
           *[(f"{d} 04", 2) for d in ("2019-11-03", "2020-11-01", "2021-11-07", "2022-11-06", "2023-11-05",
                                      "2024-11-03", "2025-11-02")],  # two rows, one stamp
           ("2022-01-01 04", 1),  # misdated as 2023
           ("2026-09-09 04", 96), ("2026-11-01 05", 1)]}  # the StatCan scrape missed them
ZONAL = [("2016-05-29 09", 11), ("2016-10-31 05", 24), ("2025-05-01 05", 1)]  # zeros in every zone; as ON


@needs_staged
def test_no_unexplained_gaps():
    load = pd.read_parquet(STAGED / "load.parquet", columns=["region", "hour_start_utc"])
    for region, df in load.groupby("region"):
        found = p.gaps(df["hour_start_utc"], first=max(pd.Timestamp("2007-01-02"), df["hour_start_utc"].min()))
        expected = EXPLAINED.get(region, ZONAL)
        assert [(f"{t:%Y-%m-%d %H}", n) for t, n in found] == sorted(expected), region
    assert set(EXPLAINED) < set(load["region"]) and load["region"].nunique() == 14


@needs_staged
def test_bc_and_alberta_stayed_on_summer_time(recent):
    """Counts and times only: 24 hours on 1 November 2026, and labels 7 and 6 hours behind UTC."""
    for region, offset in (("BC", 7), ("AB", 6)):
        r = recent[recent["region"] == region].drop_duplicates("hour_start_utc")
        local_end = r["hour_start_utc"] + (1 - offset) * HOUR
        day, hour = r["local_label"].str[:10], r["local_label"].str[11:].astype(int)
        assert (local_end == pd.to_datetime(day, format="%m/%d/%Y") + hour * HOUR).all()
        assert (day == "11/01/2026").sum() == 24


@needs_staged
def test_alberta_labels_match_the_time_of_download(recent):
    """AESO posts each hour as it ends. Had it gone back to UTC-7, its newest label would be an hour smaller."""
    newest = recent[recent["source"] == "aeso"].groupby("fetched_at_utc")["hour_start_utc"].max() + HOUR
    lag = newest.index.to_series() - newest
    assert pd.Timedelta(0) <= lag.min() < HOUR  # the smallest, since a posting can be late


# ---- label rules one at a time

@pytest.mark.parametrize("hours, labels", [
    (24, [str(n) for n in range(1, 25)]),
    (23, ["1", "2", *map(str, range(4, 25))]),
    (23, ["1", "3", *map(str, range(4, 25))]),
    (25, ["1", "2", "2*", *map(str, range(3, 25))])])
def test_hours_run_in_order(hours, labels):
    assert [p.hour_index(x, hours) for x in labels] == list(range(hours))


@pytest.mark.parametrize("label, hours", [("2*", 24), ("2*", 23), ("3*", 25), ("0", 24), ("25", 25)])
def test_strange_labels_are_refused(label, hours):
    with pytest.raises(ValueError):
        p.hour_index(label, hours)


def test_repeated_hour_goes_second_wherever_it_is_printed():
    day = date(2025, 11, 2)
    times = p.hour_ending_to_utc([(day, "1"), (day, "2*"), (day, "2"), (day, "3")], p.BC)
    assert [t.hour for t in times] == [7, 9, 8, 10]
    with pytest.raises(ValueError):
        p.hour_ending_to_utc([(date(2025, 11, 3), "2"), (date(2025, 11, 3), "2")], p.BC)


def test_2026_rules_are_known():
    for tz, name in ((p.BC, 7), (p.AB, 6)):
        assert p.local_day(date(2026, 11, 1), tz) == (datetime(2026, 11, 1, name), 24)
        assert p.local_day(date(2027, 3, 14), tz)[1] == 24
    assert p.local_day(date(2026, 11, 1), p.QC)[1] == 25


def test_ontario_ignores_daylight_time(tmp_path):
    f = tmp_path / "x.csv"
    f.write_text("\\\\note\nDate,Hour,Market Demand,Ontario Demand\n2025-07-01,1,5,6\n2025-12-01,24,7,8\n")
    assert list(p.read_ieso(f)["hour_start_utc"].astype(str)) == ["2025-07-01 05:00:00", "2025-12-02 04:00:00"]


def test_quarter_hours_need_enough_readings():
    def run(*minutes):
        t = pd.Series(pd.to_datetime([f"2026-01-01 {m}" for m in minutes]))
        out = p.quarter_hours(t, pd.Series(range(len(t)), dtype=float), t.astype(str))
        return dict(zip(out["hour_start_utc"].dt.hour, out["load_mw"], strict=True))
    assert run("00:00", "00:15", "00:15", "00:20", "00:45", "01:00") == {0: 2.0}  # quarters 0, 2, 4
    assert run("00:00", "00:15", "00:20", "01:00") == {}  # three readings, but only two quarters
    assert run("00:00", "00:15", "00:30") == {}  # last hour of the file, may still be filling
    assert run("00:00", "00:15", "00:30", "00:45") == {0: 1.5}


def make_raw(tmp_path, files):
    lines = ["fetched_at_utc,name,result,bytes,sha256,path,url,error"]
    for i, (when, body) in enumerate(files):
        (tmp_path / f"{i}.csv").write_text("Date (HE),Price ($),30Ravg ($),AIL Demand (MW)\n" + body)
        lines.append(f"{when},aeso_{i},new,1,sha{i},{i}.csv,http://x,")
    (tmp_path / "manifest.csv").write_text("\n".join(lines))
    return tmp_path


WEATHER = "eccc_bc_vancouver_1108395_2013"


@needs_samples
def test_every_version_is_kept_and_blank_hours_are_not(tmp_path, monkeypatch):
    raw = make_raw(tmp_path, [
        ("2025-07-02T12:00:00+00:00", '"07/01/2025 01","10","1","100"\n"07/03/2025 01","-","1","-"\n'),
        ("2025-07-03T12:00:00+00:00", '"07/01/2025 01","10","1","101"\n')])
    # build() always joins weather, so lend it one real sample
    sample = next(v for v in p.versions(SAMPLES) if v[1] == WEATHER)
    sample[3]["raw_path"] = SAMPLES / sample[3]["raw_path"]
    real = p.versions
    monkeypatch.setattr(p, "versions", lambda r: [*real(r), sample])
    t = p.build(raw)
    assert list(t["load"]["load_mw"]) == [100, 101] and len(t["price"]) == 2


def test_load_from_the_future_is_an_error(tmp_path):
    raw = make_raw(tmp_path, [("2025-07-01T07:00:00+00:00", '"07/01/2025 05","10","1","100"\n')])
    with pytest.raises(ValueError, match="after it was fetched"):
        p.build(raw)


def test_time_zone_data_is_the_packages_own():
    assert p.tzdata.IANA_VERSION >= "2026e"
    assert p.zone(p.AB).utcoffset(datetime(2026, 12, 1)).total_seconds() == -6 * 3600
    assert datetime(2025, 12, 1, tzinfo=p.zone(p.BC)).astimezone(UTC).hour == 8
