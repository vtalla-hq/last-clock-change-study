# Results log

Written by `analysis/run.py`. Entries are added, never edited.

## Past years only: do the checks run on real data?

- Command: `python -m analysis.run past`
- Machine: Windows 11, AMD64, Python 3.12.10
- Date: 2026-12-26
- Data: mart_analysis_panel.parquet sha256 15fa0cd0c943, fct_load_hour.parquet sha256 aead1f269491
- Code: based on commit 93a0f3c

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
- Code: based on commit 93a0f3c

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
