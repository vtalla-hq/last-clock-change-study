"""Made-up rows only, so this runs without data/."""
import sys
from pathlib import Path

import duckdb
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import history

ROWS = """
    SELECT 'src_' || lower(region) AS source, region, h AS hour_start_utc,
           strftime(h, '%Y-%m-%d %H') AS local_label,
           CASE WHEN hash(region, h) % 50 = 0 THEN NULL ELSE 1000 + hash(region, h, v) % 5000 / 7.0 END AS load_mw,
           TIMESTAMP '2026-01-01' + INTERVAL 1 DAY * v AS fetched_at_utc,
           region || '/' || v || '.csv' AS raw_path, md5(region || v) AS raw_sha256
    FROM (VALUES ('BC'), ('AB'), ('ON_TORONTO')) r(region),
         generate_series(TIMESTAMP '2023-12-30', TIMESTAMP '2025-01-02', INTERVAL 1 HOUR) t(h),
         range(3) x(v)
    WHERE v < 2 OR h >= TIMESTAMP '2024-12-01'   -- the third fetch revises the last month only
"""
# Same source, hour and fetch time from two files: only the tie-break separates them.
TIE = """
    UNION ALL SELECT 'hq', 'QC', TIMESTAMP '2024-11-03 05:00', label, mw, TIMESTAMP '2026-01-01', path, 'x'
    FROM (VALUES ('a', 1.0, 'f1'), ('b', 2.0, 'f2')) t(label, mw, path)
"""


@pytest.fixture(scope="module")
def outputs(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("history")
    src = tmp / "load.parquet"
    duckdb.sql(f"COPY ({ROWS} {TIE}) TO '{src}' (FORMAT parquet)")
    for engine in ("duckdb", "spark"):
        stale = tmp / engine / "region=GONE" / "year=1999"
        stale.mkdir(parents=True)  # left by an earlier run; must be replaced
        duckdb.sql(f"COPY (SELECT 1 AS load_mw) TO '{stale / 'old.parquet'}' (FORMAT parquet)")
        getattr(history, f"with_{engine}")(src, tmp / engine)
    return tmp


COLUMNS = "source, region, year, hour_start_utc, local_label, load_mw, fetched_at_utc, raw_path, raw_sha256"


def read(folder):
    return f"(SELECT {COLUMNS} FROM read_parquet('{folder}/**/*.parquet', hive_partitioning = true))"


def test_engines_write_the_same_rows(outputs):
    a, b = read(outputs / "duckdb"), read(outputs / "spark")
    only_duckdb = duckdb.sql(f"FROM {a} EXCEPT ALL FROM {b}").fetchall()
    only_spark = duckdb.sql(f"FROM {b} EXCEPT ALL FROM {a}").fetchall()
    assert (only_duckdb[:3], only_spark[:3]) == ([], [])


def test_engines_write_the_same_folders_and_types(outputs):
    def layout(engine):
        root = outputs / engine
        return {p.parent.relative_to(root).as_posix() for p in root.rglob("*.parquet")}

    def types(engine):
        return duckdb.sql(f"DESCRIBE FROM {read(outputs / engine)}").fetchall()

    assert layout("duckdb") == layout("spark")
    assert "region=ON_TORONTO/year=2024" in layout("spark")
    assert not any("GONE" in folder for folder in layout("spark"))
    assert types("duckdb") == types("spark")


@pytest.mark.parametrize("engine", ["duckdb", "spark"])
def test_newest_copy_wins(outputs, engine):
    rows = read(outputs / engine)
    hours = duckdb.sql("SELECT count(*) FROM generate_series(TIMESTAMP '2023-12-30', TIMESTAMP '2025-01-02',"
                       " INTERVAL 1 HOUR)").fetchall()[0][0]
    assert duckdb.sql(f"SELECT count(*) FROM {rows}").fetchall()[0][0] == 3 * hours + 1
    assert duckdb.sql(f"SELECT DISTINCT raw_path FROM {rows} WHERE region = 'BC' AND hour_start_utc >= '2024-12-01'"
                      ).fetchall() == [("BC/2.csv",)]
    assert duckdb.sql(f"SELECT raw_path FROM {rows} WHERE region = 'QC'").fetchall() == [("f2",)]
