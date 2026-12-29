# Results log

Written by `analysis/run.py`. Entries are added, never edited, except that commit ids were updated when this copy was made.

## Past years only: do the checks run on real data?

- Command: `python -m analysis.run past`
- Machine: Windows 11, AMD64, Python 3.12.10
- Date: 2026-12-26
- Data: mart_analysis_panel.parquet sha256 15fa0cd0c943, fct_load_hour.parquet sha256 aead1f269491
- Code: based on commit 50d0692

No 2026 rows were used. The first table is a raw comparison with no weather or calendar terms.

| periods | pair | years | mean % | sd | lowest % | highest % |
| --- | --- | --- | --- | --- | --- | --- |
| Days -28 to -1 against -56 to -29 | BC minus ON_EX_NW | 19 | 10.95 | 3.57 | 4.49 | 19.27 |
| Days -28 to -1 against -56 to -29 | AB minus ON_EX_NW | 19 | 6.35 | 2.82 | 2.50 | 12.74 |
| 28 days after against 28 before | ON_EX_NW minus QC | 7 | -13.47 | 3.11 | -17.23 | -9.23 |

Synthetic control for 2025, when BC and Alberta both changed clocks:

| region | miss before, % | gap after, % | weights |
| --- | --- | --- | --- |
| BC | 3.68 | -7.04 | QC 0.76, ON_OTTAWA 0.16, ON_BRUCE 0.08 |
| AB | 2.57 | -3.67 | QC 0.47, ON_NORTHEAST 0.26, ON_TORONTO 0.18, ON_BRUCE 0.08 |

## Past years only: do the checks run on real data?

- Command: `python -m analysis.run past`
- Machine: Windows 11, AMD64, Python 3.12.10
- Date: 2026-12-26
- Data: mart_analysis_panel.parquet sha256 15fa0cd0c943, fct_load_hour.parquet sha256 aead1f269491, dim_weather.parquet sha256 41809313b4eb
- Code: based on commit 50d0692

No 2026 rows were used. The first table is a raw comparison with no weather or calendar terms.

| periods | pair | years | mean % | sd | lowest % | highest % |
| --- | --- | --- | --- | --- | --- | --- |
| Days -28 to -1 against -56 to -29 | BC minus ON_EX_NW | 19 | 10.95 | 3.57 | 4.49 | 19.27 |
| Days -28 to -1 against -56 to -29 | AB minus ON_EX_NW | 19 | 6.35 | 2.82 | 2.50 | 12.74 |
| 28 days after against 28 before | ON_EX_NW minus QC | 7 | -13.47 | 3.11 | -17.23 | -9.23 |

Synthetic control for 2025, adjusted for heating degrees. Both provinces changed clocks, so the gap after should be near 0; its size shows how far off this method can be:

| region | miss before, % | gap after, % | weights |
| --- | --- | --- | --- |
| BC | 3.89 | -3.50 | ON_NORTHEAST 0.52, QC 0.42, ON_BRUCE 0.06 |
| AB | 2.66 | -2.76 | ON_NORTHEAST 0.49, QC 0.42, ON_BRUCE 0.10 |

## Past years only: do the checks run on real data?

- Command: `python -m analysis.run past`
- Machine: Linux 6.18.58.1-microsoft-standard-WSL2, x86_64, Python 3.12.16
- Date: 2026-12-27
- Data: mart_analysis_panel.parquet sha256 15fa0cd0c943, fct_load_hour.parquet sha256 aead1f269491, dim_weather.parquet sha256 41809313b4eb
- Code: based on commit ba56ba6

No 2026 rows were used. The first table is a raw comparison with no weather or calendar terms.

| periods | pair | years | mean % | sd | lowest % | highest % |
| --- | --- | --- | --- | --- | --- | --- |
| Days -28 to -1 against -56 to -29 | BC minus ON_EX_NW | 19 | 10.95 | 3.57 | 4.49 | 19.27 |
| Days -28 to -1 against -56 to -29 | AB minus ON_EX_NW | 19 | 6.35 | 2.82 | 2.50 | 12.74 |
| 28 days after against 28 before | ON_EX_NW minus QC | 7 | -13.47 | 3.11 | -17.23 | -9.23 |

The main model with each past year in turn as the fake event, to read the 2026 numbers against:

| estimate | years | mean % | lowest % | highest % | 90th percentile of size, % |
| --- | --- | --- | --- | --- | --- |
| The main estimate | 19 | 0.03 | -2.80 | 2.49 | 2.64 |
| Provinces moved together before the change | 19 | 0.02 | -2.49 | 4.55 | 1.90 |
| Fake treatment: Ontario against Quebec | 7 | 0.01 | -2.53 | 1.40 | 1.85 |

Synthetic control for 2025, adjusted for heating degrees. Both provinces changed clocks, so the gap after should be near 0. Its size shows how far off this method can be:

| region | miss before, % | gap after, % | weights |
| --- | --- | --- | --- |
| BC | 3.89 | -3.50 | ON_NORTHEAST 0.52, QC 0.42, ON_BRUCE 0.06 |
| AB | 2.66 | -2.76 | ON_NORTHEAST 0.49, QC 0.42, ON_BRUCE 0.10 |

## Effect of staying on daylight time, 2026: Primary window

- Command: `python -m analysis.run final --unseal --last-day 28`
- Machine: Linux 6.18.58.1-microsoft-standard-WSL2, x86_64, Python 3.12.16
- Date: 2026-12-27
- Data: mart_analysis_panel.parquet sha256 15fa0cd0c943, fct_load_hour.parquet sha256 aead1f269491, dim_weather.parquet sha256 41809313b4eb
- Code: based on commit 072cf8f

**Primary window.**

### headline

| scope | daily_pct | low | high | p_value | verdict |
| --- | --- | --- | --- | --- | --- |
| Average of BC and Alberta | 0.62 | -2.02 | 3.26 | 0.95 | Too early to tell |
| BC | 1.36 |  |  |  |  |
| Alberta | -0.13 |  |  |  |  |

### hourly

| region | local_hour | pct | largest_fake_year_pct |
| --- | --- | --- | --- |
| AB | 0 | -1.06 | 5.83 |
| AB | 1 | -0.13 | 5.83 |
| AB | 2 | 0.31 | 5.83 |
| AB | 3 | 0.78 | 5.83 |
| AB | 4 | 1.18 | 5.83 |
| AB | 5 | 1.94 | 5.83 |
| AB | 6 | -0.23 | 5.83 |
| AB | 7 | -0.08 | 5.83 |
| AB | 8 | 0.79 | 5.83 |
| AB | 9 | 0.36 | 5.83 |
| AB | 10 | 0.63 | 5.83 |
| AB | 11 | -0.12 | 5.83 |
| AB | 12 | -0.62 | 5.83 |
| AB | 13 | -1.05 | 5.83 |
| AB | 14 | -1.75 | 5.83 |
| AB | 15 | -2.55 | 5.83 |
| AB | 16 | -2.56 | 5.83 |
| AB | 17 | -0.68 | 5.83 |
| AB | 18 | 0.99 | 5.83 |
| AB | 19 | 0.28 | 5.83 |
| AB | 20 | 0.43 | 5.83 |
| AB | 21 | 0.29 | 5.83 |
| AB | 22 | 0.16 | 5.83 |
| AB | 23 | 0.18 | 5.83 |
| BC | 0 | 0.56 | 5.83 |
| BC | 1 | 0.97 | 5.83 |
| BC | 2 | 1.41 | 5.83 |
| BC | 3 | 1.57 | 5.83 |
| BC | 4 | 1.40 | 5.83 |
| BC | 5 | 1.74 | 5.83 |
| BC | 6 | -0.38 | 5.83 |
| BC | 7 | 0.44 | 5.83 |
| BC | 8 | 1.72 | 5.83 |
| BC | 9 | 2.12 | 5.83 |
| BC | 10 | 2.81 | 5.83 |
| BC | 11 | 2.48 | 5.83 |
| BC | 12 | 2.31 | 5.83 |
| BC | 13 | 2.09 | 5.83 |
| BC | 14 | 0.83 | 5.83 |
| BC | 15 | -1.20 | 5.83 |
| BC | 16 | -3.30 | 5.83 |
| BC | 17 | 0.43 | 5.83 |
| BC | 18 | 3.37 | 5.83 |
| BC | 19 | 2.24 | 5.83 |
| BC | 20 | 2.38 | 5.83 |
| BC | 21 | 2.52 | 5.83 |
| BC | 22 | 2.25 | 5.83 |
| BC | 23 | 1.98 | 5.83 |

### fake_years

| year | daily_pct | max_abs_hourly_pct |
| --- | --- | --- |
| 2007 | -0.63 | 3.96 |
| 2008 | -0.02 | 1.94 |
| 2009 | 0.83 | 4.76 |
| 2010 | 1.68 | 5.00 |
| 2011 | 2.49 | 5.83 |
| 2012 | 1.53 | 4.20 |
| 2013 | 1.41 | 4.02 |
| 2014 | -1.69 | 5.11 |
| 2015 | 2.13 | 5.82 |
| 2016 | 0.84 | 1.94 |
| 2017 | 1.99 | 4.61 |
| 2018 | -2.70 | 4.20 |
| 2019 | -2.63 | 4.02 |
| 2020 | 1.92 | 3.91 |
| 2021 | -1.27 | 3.65 |
| 2022 | -0.81 | 5.66 |
| 2023 | -0.95 | 3.22 |
| 2024 | -0.80 | 4.30 |
| 2025 | -2.80 | 5.04 |

### checks

| check | daily_pct |
| --- | --- |
| Provinces moved together before the change | 1.28 |
| Fake treatment: Ontario against Quebec | 1.21 |
| Without 2020 and 2021 | 0.67 |
| Without 2007 | 0.57 |
| Without 2008 | 0.66 |
| Without 2009 | 0.66 |
| Without 2010 | 0.68 |
| Without 2011 | 0.73 |
| Without 2012 | 0.70 |
| Without 2013 | 0.70 |
| Without 2014 | 0.53 |
| Without 2015 | 0.72 |
| Without 2016 | 0.66 |
| Without 2017 | 0.70 |
| Without 2018 | 0.51 |
| Without 2019 | 0.51 |
| Without 2020 | 0.73 |
| Without 2021 | 0.56 |
| Without 2022 | 0.57 |
| Without 2023 | 0.57 |
| Without 2024 | 0.57 |
| Without 2025 | 0.47 |
| Alberta without its dearest 5% of hours | -0.18 |

### synthetic_control

| region | pct | pre_rmse_pct | weights |
| --- | --- | --- | --- |
| BC | 2.62 | 3.52 | ON_NORTHEAST 0.46, QC 0.42, ON_TORONTO 0.13 |
| AB | 3.62 | 2.57 | QC 0.79, ON_NORTHEAST 0.21 |


## Not planned: the estimate with only recent years for comparison

- Command: `python -c "from analysis.main_effect import estimate_effect as e; from analysis.panel import *; w = study_window(load_panel(unseal=True)); print([(y, e(w[w['year'] >= y]).daily_pct) for y in (2007, 2016, 2019, 2022)])"`
- Machine: Linux 6.18.58.1-microsoft-standard-WSL2, x86_64, Python 3.12.16
- Date: 2026-12-27
- Data: mart_analysis_panel.parquet sha256 15fa0cd0c943
- Code: based on commit d7d5637

**Run after the result was known, because a reviewer noticed that the fake years drift.** It doesn't replace the planned
estimate. It shows how much the answer depends on which earlier years count as normal.

| earlier years used | daily_pct |
| --- | --- |
| 2007 to 2025 | 0.62 |
| 2016 to 2025 | 1.28 |
| 2019 to 2025 | 1.58 |
| 2022 to 2025 | 2.23 |
