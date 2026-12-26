# Spark and DuckDB on the same job

Written by `python spark/timing.py 5` on 2026-12-26. Don't edit by hand.

- **Machine:** AMD Ryzen 7 5800X 8-Core Processor, 16 threads and 7.7 GB RAM visible, Linux-6.18.58.1-microsoft-standard-WSL2-x86_64-with-glibc2.43, Python 3.12.16, openjdk version "21.0.13.1" 2026-11-17, Spark 4.3.0, DuckDB 2.0.1
- **Other work on it:** load average 1.1 before the first run (0 is idle)
- **Input:** `data/staged/load.parquet`, 2,820,786 rows, 24.9 MB
- **Output:** 2,812,270 rows from each engine, checked to be identical, in folders by region and year
- **Command timed, one after the other, 5 times each:** `python spark/history.py <engine> <input> <output>`

| Engine | Median, whole command (s) | Median, job only (s) | Each run, whole command (s) |
|---|---|---|---|
| duckdb | 2.89 | 2.79 | 3.65, 5.31, 2.63, 2.89, 2.69 |
| spark | 16.77 | 16.17 | 28.42, 17.79, 16.77, 16.29, 16.31 |

Whole command, Spark's median is 5.8 times DuckDB's. "Job only" leaves out starting
Python; for Spark it still includes starting the Java engine, as any real run would.

This says nothing about data too big for one machine, which is what Spark is for. At this size
the project uses DuckDB, and the Spark job is here to show the same result from both.
