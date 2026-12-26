"""Write SYNTHETIC Parquet inputs to dbt/fixtures, in the shape docs/CONTRACT.md promises.

Every number is made up: each region gets one daily shape that repeats in every year, before and
after every clock change. Nothing here says anything about real demand, and no result from it counts.
"""
import csv
import shutil
import zoneinfo
from datetime import datetime, timedelta, timezone
from pathlib import Path

import duckdb

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"
START, END = datetime(2025, 3, 1, 8, tzinfo=timezone.utc), datetime(2026, 12, 15, 8, tzinfo=timezone.utc)
BASE_MW = {"BC": 7000, "AB": 10000, "QC": 22000, "ON": 16000, "ON_NORTHWEST": 500, "ON_NORTHEAST": 1300,
           "ON_OTTAWA": 1100, "ON_EAST": 1000, "ON_TORONTO": 5500, "ON_ESSA": 1000, "ON_BRUCE": 100,
           "ON_SOUTHWEST": 3000, "ON_NIAGARA": 500, "ON_WEST": 1700}

# What each defect does to a table, and the tests that must fail because of it.
DEFECTS = {
    "missing hours": ("load", "delete from t where region = 'BC' and hour_start_utc between '2025-06-10 03:00' and '2025-06-10 07:00'",
                      {"assert_no_unexplained_gaps"}),
    "row loaded twice": ("load", "insert into t select * from t where region = 'AB' limit 5",
                         {"unique_together_stg_load"}),
    "one source shifted by an hour": ("load", "update t set hour_start_utc = hour_start_utc - interval 1 hour where source = 'aeso'",
                                      {"assert_hour_label_matches_utc"}),
    "BC converted with pre-2026 clock rules": (
        "load", "update t set hour_start_utc = hour_start_utc + interval 1 hour where region = 'BC' and hour_start_utc >= '2026-11-01 09:00'",
        {"assert_hour_label_matches_utc", "assert_no_unexplained_gaps", "assert_known_day_lengths"}),
    "Ontario's repeated hour dropped": ("load", "delete from t where region = 'ON' and hour_start_utc = '2026-11-01 06:00'",
                                        {"assert_known_day_lengths", "assert_no_unexplained_gaps"}),
    "zero instead of missing": ("load", "update t set load_mw = 0 where region = 'QC' and hour_start_utc = '2025-07-01 00:00'",
                                {"assert_load_within_region_bounds"}),
    "unknown region": ("load", "update t set region = 'ON_NOWHERE' where region = 'ON_WEST'",
                       {"relationships_stg_load_region"}),
    "hours that haven't happened": ("load", "update t set fetched_at_utc = '2026-12-01 00:00'",
                                    {"assert_load_hour_had_ended"}),
    "temperature in Fahrenheit": ("weather", "update t set temp_c = temp_c * 9 / 5 + 32 where station = 'on_toronto'",
                                  {"in_range_stg_weather_temp_c"}),
}


def labels():
    """The hour as each publisher prints it. Worked out here from tzdata, not from the project's models."""
    zoneinfo.reset_tzpath([])
    zones = {"BC": zoneinfo.ZoneInfo("America/Vancouver"), "AB": zoneinfo.ZoneInfo("America/Edmonton")}
    hour, t = timedelta(hours=1), START
    while t < END:
        for region, zone in zones.items():
            local, end = t.astimezone(zone), (t + hour).astimezone(zone)
            n = local.hour + 1 + (end.utcoffset() > local.utcoffset())  # 01, 03 when clocks spring forward
            repeated = local.fold and local.hour == 1
            yield region, t, f"{local:%m/%d/%Y} {f'{n:02}' if region == 'AB' else n}{'*' if repeated else ''}"
        est = t - 5 * hour
        yield "ON", t, f"{est:%Y-%m-%d} {est.hour + 1}"
        history = t.year < 2026
        yield "QC", t, f"{t + hour:%Y-%m-%dT%H:%M:%S}+00:00" if history else f"{t:%Y-%m-%dT%H:%M:%S}"
        t += hour


def make(folder=FIXTURES, defect=None):
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    names = folder / "labels.csv"
    with names.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["publisher", "hour_start_utc", "local_label"])
        w.writerows((p, f"{t:%Y-%m-%d %H:%M:%S}", s) for p, t, s in labels())
    db = duckdb.connect()
    db.execute("create table label as select * from read_csv(?, types={'hour_start_utc': 'timestamp', 'local_label': 'varchar'})",
               [str(names)])
    db.execute("create table base (region varchar, mw double)")
    db.executemany("insert into base values (?, ?)", list(BASE_MW.items()))
    file = "'SYNTHETIC/fixture' as raw_path, 'synthetic' as raw_sha256"
    db.execute(f"""
        create table load as
        select
            case when region = 'BC' then 'bch_yearly' when region = 'AB' then 'aeso' when region = 'ON' then 'ieso_demand'
                 when region like 'ON_%' then 'ieso_zonal' when hour_start_utc < '2026-01-01' then 'hq_history'
                 else 'hfed' end as source,
            region, hour_start_utc, local_label,
            round(mw * (1 + 0.15 * sin(2 * pi() * extract(hour from hour_start_utc) / 24))) as load_mw,
            timestamp '2026-12-16 00:00' as fetched_at_utc, {file}
        from base join label on publisher = left(region, 2)
    """)
    # A second fetch: every tenth hour corrected, the rest repeated as they were.
    db.execute("""
        insert into load
        select source, region, hour_start_utc, local_label,
               load_mw + case when extract(day from hour_start_utc) = 10 then 7 else 0 end,
               timestamp '2026-12-17 00:00', 'SYNTHETIC/fixture_refetch', raw_sha256
        from load where hour_start_utc >= '2026-10-01' and source <> 'hq_history'
    """)
    db.execute(f"""
        create table price as
        select 'AB' as region, hour_start_utc, 50.0 as price_cad_mwh, timestamp '2026-12-16 00:00' as fetched_at_utc, {file}
        from label where publisher = 'AB'
    """)
    db.execute(f"""
        create table weather as
        select station, 'SYNTHETIC' as climate_id, province as region, hour_start_utc as hour_utc,
               8.0 - 18 * cos(2 * pi() * (dayofyear(hour_start_utc) - 15) / 365) as temp_c, temp_c - 4 as dew_point_c,
               timestamp '2026-12-16 00:00' as fetched_at_utc, {file}
        from label cross join read_csv('{(FIXTURES.parent / "seeds" / "weather_station.csv").as_posix()}')
        where publisher = 'ON'
    """)
    if defect:
        table, sql, _ = DEFECTS[defect]
        db.execute(f"alter table {table} rename to t")
        db.execute(sql)
        db.execute(f"alter table t rename to {table}")
    for table in ("load", "price", "weather"):
        db.execute(f"copy {table} to '{(folder / table).as_posix()}.parquet' (format parquet)")
    db.close()
    names.unlink()


if __name__ == "__main__":
    make()
    print(f"SYNTHETIC inputs written to {FIXTURES}")
