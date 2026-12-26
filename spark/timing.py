"""Time both engines on the real staged file and write spark/TIMING.md.

    python spark/timing.py [runs]     # default 5; run in WSL or Linux
"""
import os
import platform
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from datetime import date
from importlib.metadata import version
from pathlib import Path

import duckdb

HERE = Path(__file__).resolve().parent
SRC = HERE.parent / "data" / "staged" / "load.parquet"


def machine():
    cpu = next(line.split(":")[1].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
               if line.startswith("model name"))
    ram = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") / 2**30
    java = subprocess.run(["java", "-version"], capture_output=True, text=True, check=True).stderr.splitlines()[0]
    return (f"{cpu}, {os.cpu_count()} threads and {ram:.1f} GB RAM visible, {platform.platform()}, "
            f"Python {platform.python_version()}, {java}, Spark {version('pyspark')}, DuckDB {version('duckdb')}")


def main(runs):
    times = {"duckdb": [], "spark": []}
    busy = os.getloadavg()[0]
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp, "load.parquet")  # a local copy, so the Windows drive isn't what gets timed
        shutil.copy(SRC, src)
        rows = duckdb.sql(f"SELECT count(*) FROM '{src}'").fetchall()[0][0]
        kept = {}
        for _ in range(runs):
            for engine in times:  # alternating, so a slow spell on the machine hits both
                out = Path(tmp, engine)
                start = time.perf_counter()
                done = subprocess.run([sys.executable, HERE / "history.py", engine, src, out],
                                      capture_output=True, text=True, check=True)
                total = time.perf_counter() - start
                times[engine].append((total, float(re.search(r": ([\d.]+) s", done.stdout)[1])))
                kept[engine] = duckdb.sql(f"SELECT count(*) FROM '{out}/**/*.parquet'").fetchall()[0][0]
        both = [f"(SELECT * FROM read_parquet('{tmp}/{e}/**/*.parquet', hive_partitioning = true))" for e in times]
        for a, b in (both, both[::-1]):
            if duckdb.sql(f"FROM {a} EXCEPT ALL FROM {b}").fetchall():
                raise SystemExit("the two engines wrote different rows; a timing would mean nothing")
        size = src.stat().st_size / 1e6

    med = {e: [statistics.median(t[i] for t in ts) for i in (0, 1)] for e, ts in times.items()}
    table = "\n".join(f"| {e} | {med[e][0]:.2f} | {med[e][1]:.2f} | {', '.join(f'{t[0]:.2f}' for t in times[e])} |"
                      for e in times)
    (HERE / "TIMING.md").write_text(f"""# Spark and DuckDB on the same job

Written by `python spark/timing.py {runs}` on {date.today()}. Don't edit by hand.

- **Machine:** {machine()}
- **Other work on it:** load average {busy:.1f} before the first run (0 is idle)
- **Input:** `data/staged/load.parquet`, {rows:,} rows, {size:.1f} MB
- **Output:** {kept['duckdb']:,} rows from each engine, checked to be identical, in folders by region and year
- **Command timed, one after the other, {runs} times each:** `python spark/history.py <engine> <input> <output>`

| Engine | Median, whole command (s) | Median, job only (s) | Each run, whole command (s) |
|---|---|---|---|
{table}

Whole command, Spark's median is {med['spark'][0] / med['duckdb'][0]:.1f} times DuckDB's. "Job only" leaves out starting
Python; for Spark it still includes starting the Java engine, as any real run would.

This says nothing about data too big for one machine, which is what Spark is for. At this size
the project uses DuckDB, and the Spark job is here to show the same result from both.
""", encoding="utf-8", newline="\n")
    print((HERE / "TIMING.md").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 5)
