"""Build, test and export the warehouse. From the repo root:

    uv run --project dbt python dbt/run.py               # everything below, in order
    uv run --project dbt python dbt/run.py --only staged # one stage: fixtures, broken or staged

1. Regenerate the clock-rule and holiday seeds from pinned packages.
2. fixtures: build and test on synthetic data. Its marts stay in dbt/target/fixture_marts.
3. broken: damage the synthetic data one way at a time and check the right tests fail.
4. staged: build and test on data/staged, then export to data/marts. Skipped if there's no staged
   data. Nothing is exported unless every test passes.

dbt runs inside this process, so it works where the dbt.exe launcher is blocked.
"""
import argparse
import os
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "scripts"))

import duckdb  # noqa: E402
import make_fixtures  # noqa: E402
import make_seeds  # noqa: E402
from dbt.adapters.duckdb.connections import DuckDBConnectionManager  # noqa: E402
from dbt.cli.main import dbtRunner  # noqa: E402

TABLES = ("load", "price", "weather")
MARTS = ("fct_load_hour", "fct_load_revision", "dim_region", "dim_clock_rule", "dim_weather", "mart_analysis_panel")


def dbt(inputs, database, *args):
    """Run one dbt command. Returns (succeeded, {node name: status})."""
    os.environ["STAGED_DIR"] = Path(inputs).resolve().as_posix()
    os.environ["DBT_DUCKDB_PATH"] = database.as_posix()
    result = dbtRunner().invoke([*args, "--no-use-colors", "--project-dir", str(HERE), "--profiles-dir", str(HERE), "--target", "duckdb"])
    DuckDBConnectionManager.close_all_connections()  # or the file stays locked for the next step
    if result.exception:
        raise result.exception
    return result.success, {r.node.name: str(r.status) for r in result.result}


def export(database, folder):
    folder.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(database), read_only=True) as db:
        for mart in MARTS:
            part = folder / f"{mart}.part"
            db.execute(f"copy (select * from {mart} order by all) to '{part.as_posix()}' (format parquet, compression zstd)")
            part.replace(folder / f"{mart}.parquet")
            print(f"  {mart}: {db.execute(f'select count(*) from {mart}').fetchone()[0]:,} rows")
    print(f"  written to {folder}")


def build(inputs, name, out):
    database = HERE / "target" / f"{name}.duckdb"
    database.parent.mkdir(exist_ok=True)
    database.unlink(missing_ok=True)
    ok, results = dbt(inputs, database, "build", "--quiet")
    print(f"{name}: " + ", ".join(f"{n} {status}" for status, n in sorted(Counter(
        "built" if s.startswith(("CREATE", "INSERT", "OK")) or s == "success" else s for s in results.values()).items())))
    if not ok:
        print(f"{name}: tests failed, nothing exported")
        return False
    export(database, out)
    return True


def broken():
    """Each defect must make its own tests fail. A defect nobody notices is a failure here."""
    all_caught, report = True, []
    for defect, (_, _, expected) in make_fixtures.DEFECTS.items():
        folder, database = HERE / "target" / "broken", HERE / "target" / "broken.duckdb"
        make_fixtures.make(folder, defect)
        database.unlink(missing_ok=True)
        for command in ("seed", "run"):
            if not dbt(folder, database, command, "--quiet")[0]:
                raise SystemExit(f"{defect}: dbt {command} itself failed, so the tests were never tried")
        _, results = dbt(folder, database, "test", "--quiet", "--select", "test_type:data")
        failed = {name for name, status in results.items() if status == "fail"}
        missed = {e for e in expected if not any(name.startswith(e) for name in failed)}
        all_caught = all_caught and not missed
        report.append(f"  {'MISSED' if missed else 'caught'}  {defect}: "
                      + (f"these should have failed: {sorted(missed)}" if missed else ", ".join(sorted(failed))))
    print("\nDeliberately broken synthetic data")
    print("\n".join(report))
    return all_caught


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--only", choices=["fixtures", "broken", "staged"])
    only = parser.parse_args().only
    staged = Path(os.environ.get("STAGED_DIR") or HERE.parent / "data" / "staged")
    make_seeds.main()
    ok = True
    if only in (None, "fixtures"):
        print("\n== SYNTHETIC fixtures ==")
        make_fixtures.make()
        ok = build(make_fixtures.FIXTURES, "fixtures", HERE / "target" / "fixture_marts")
    if ok and only in (None, "broken"):
        ok = broken()
    if ok and only in (None, "staged"):
        print(f"\n== {staged} ==")
        if all((staged / f"{t}.parquet").exists() for t in TABLES):
            ok = build(staged, "last_clock_change", HERE.parent / "data" / "marts")
        else:
            print("No staged data yet, so nothing was written to data/marts.")
            ok = only is None
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
