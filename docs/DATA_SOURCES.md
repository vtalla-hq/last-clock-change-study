# Data sources: what was checked on 2026-12-26

Coverage was checked by timestamp and row count only. While testing URLs, a few raw rows
were printed to the terminal: Alberta 1 Nov 2026 hours 1-2 and 29 Nov hour 24, plus some
December rows for Alberta, Ontario and Quebec. Nothing was plotted, averaged or compared.

| Source | Saved | Hour labels, as seen in the files |
|---|---|---|
| BC Hydro | Yearly 2001 to 30 Nov 2026, plus current month | Hour ending, local time. 23 rows in March; 25 in Nov 2024 and Nov 2025 |
| AESO (Alberta) | 2001 to now, load and price, no key needed | Hour ending, local time. The repeated hour is `02*` |
| IESO (Ontario) | Demand from May 2002, zonal from 2003 | Hour ending, 24 rows every day, so Eastern Standard Time all year |
| Hydro-Quebec live | Rolling two-day window, 15 minutes | UTC |
| Hydro-Quebec history | Hourly, 2019 to 2025 | UTC offset included; label meaning not yet checked |
| StatCan HFED (Quebec) | Jan 2026 to now | UTC, with local time and offset |
| ECCC weather | 12 stations, 1 Nov 2026 to now | Local standard time, plus UTC |

## Traps
- **Weather stations moved too.** For BC and Alberta stations, ECCC's "local standard time"
  changed on 1 Nov 2026: Vancouver from UTC-8 to UTC-7, Edmonton and Calgary from UTC-7 to
  UTC-6. Use `UTC_DATE`; never add a fixed offset to `LOCAL_DATE`.
- **Hydro-Quebec leaves a gap.** Its history file stops at the end of 2025 and its live feed
  keeps two days. HFED, a StatCan scrape of the live feed, fills 2026. It has holes:
  96 hours missing in September and 1 in November. It also contains repeated and
  irregular timestamps.
- **AESO's end date is exclusive**, and the yearly file can contain rows for hours that
  haven't happened yet. Its report server refuses HTTPS, so those files come over plain HTTP.
- **BC's 2026 file has "2025" in its sheet name.** Trust the dates, not the title.

## Not collected yet
- Weather before November 2026. ECCC keeps it available, so it isn't urgent.
- Manitoba: the brief says it publishes no hourly demand. Not checked.
