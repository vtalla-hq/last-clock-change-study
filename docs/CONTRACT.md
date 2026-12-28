# Contract between folders

`ingest/download.py` -> `data/raw/<name>/<stamp>_<sha>.<ext>` + `data/raw/manifest.csv`
`ingest/parse.py` -> `data/staged/*.parquet` -> dbt (DuckDB locally, Snowflake optional) -> `data/marts/*.parquet`

All times named `_utc` are UTC, stored without a zone. An hour is named by its START.

**load.parquet**: source, region (`BC`, `AB`, `ON`, `ON_<ZONE>`, `QC`), hour_start_utc, local_label (as printed
in the file), load_mw, fetched_at_utc, raw_path, raw_sha256. Every fetched version of a row is kept.
**price.parquet**: region, hour_start_utc, price_cad_mwh, fetched_at_utc, raw_path, raw_sha256
**weather.parquet**: station (as in download.py), climate_id, region, hour_utc, temp_c, dew_point_c, fetched_at_utc, raw_path, raw_sha256

Marts (dbt): `fct_load_hour` (latest version per region and hour, with local date, local hour, version count),
`fct_load_revision`, `dim_region`, `dim_clock_rule`, `dim_weather` (region-hour), `mart_analysis_panel`
(the model's input: region, year, days_from_change, local_hour, load_mw, temperature terms, holiday, weekday, price).

2 to 29 November 2026 was opened once, on 2026-12-27. Demand after 29 November 2026 stays closed until a secondary window in
the plan is run: until then, checks on it use counts, gaps and timestamps only.
