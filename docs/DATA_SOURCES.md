# Data sources: what was checked on 2026-12-26

Coverage was checked by timestamp and row count only. While testing URLs, a few raw rows
were printed to the terminal: Alberta 1 Nov 2026 hours 1-2 and 29 Nov hour 24, plus some
December rows for Alberta, Ontario and Quebec. Nothing was plotted, averaged or compared.
While writing the parser later that day, file headers were printed with the rows under them: Alberta
1 Nov 2026 hours 1-20 (load and price) and Quebec's 15-minute readings for 25 Dec 2026, midnight to
about 6 a.m. Again nothing was plotted, averaged or compared.

| Source | Saved | Hour labels, as seen in the files |
|---|---|---|
| BC Hydro | Yearly 2001 to 30 Nov 2026, plus current month | Hour ending, local time. The repeated hour is a second `2` (2001-2011, 2020) or `2*`. 24 rows on 1 Nov 2026 |
| AESO (Alberta) | 2001 to now, load and price, no key needed | Hour ending, local time. The repeated hour is `02*` |
| IESO (Ontario) | Demand from May 2002, zonal from 2003 | Hour ending, 24 rows every day, so Eastern Standard Time all year |
| Hydro-Quebec live | Rolling two-day window, 15 minutes | UTC |
| Hydro-Quebec history | Hourly, 2019 to 2025 | UTC offset included; the label is the hour's END |
| StatCan HFED (Quebec) | Jan 2026 to now | UTC, with local time and offset |
| ECCC weather | 12 airports, 2007 to now | Reading at that moment. Local standard time, plus UTC |

## Traps
- **Weather stations moved too.** For BC and Alberta stations, ECCC's "local standard time"
  changed on 1 Nov 2026: Vancouver from UTC-8 to UTC-7, Edmonton and Calgary from UTC-7 to
  UTC-6. Use `UTC_DATE`; never add a fixed offset to `LOCAL_DATE`.
- **Weather stations were renumbered** between 2009 and 2013. `OLD_STATIONS` in `ingest/download.py`
  maps each to its earlier id. Where both report an hour, the parser keeps the current id.
- **Hydro-Quebec leaves a gap.** Its history file stops at the end of 2025 and its live feed
  keeps two days. HFED, a StatCan scrape of the live feed, fills 2026. It has holes:
  96 hours missing in September and 1 in November. It also contains irregular timestamps.
- **HFED's end date loses 45 minutes.** Asking for data up to the 1st stops at 23:00 the day before,
  so the downloader asks for one day more.
- **Hydro-Quebec's history has two hours with one stamp** at every fall clock change. The file doesn't
  say which is which, so both are left out (2 hours a year, on the day the plan drops). It also dates
  the last hour of 2021 as 2022's; that row is left out too.
- **BC's spring row.** The skipped hour appears as a 0 or blank row in 2001-2011 and 2016-2020, and is
  absent in other years. In 2013 and 2025 `2*` is printed before `2`; the star decides, not the order.
- **IESO's zonal files** are all zeros for 11 hours on 29 May 2016 and all of 31 October 2016
  (left out). In 83 other hours before November 2026 the zones miss the Ontario total by over 10%, mostly
  1-4 January 2017 and 29 September 2023; a few zone values are negative. Those are kept as published.
- **AESO's end date is exclusive**, and the yearly file can contain rows for hours that
  haven't happened yet. Its report server refuses HTTPS, so those files come over plain HTTP.
- **BC's 2026 file has "2025" in its sheet name.** Trust the dates, not the title.

## How the hour labels were checked
`uv run pytest tests/ingest` repeats all of this and shows that a one-hour shift fails.
- **Evening rise.** On December and January weekdays the steepest rise in demand sits near sunset.
  Median gap over the years: BC -0.13 h, Alberta -0.12 h, Toronto -0.17 h, Quebec history -0.36 h, HFED -0.34 h.
- **Quebec history against HFED.** They share four hours, on 31 December 2025. Read as hour ends they
  differ by 115 MW on average; read as hour starts, by 576 MW. The file also begins at 01:00 on 1 January 2019.
- **Clock changes.** The weekday morning rise keeps its local hour across every change from 2007 on,
  which would fail if summer rows alone were an hour out.
- **Weather.** Temperature peaks 2 to 3.5 solar hours after noon, alike under each airport's old and new id.
- **Alberta after 1 November 2026.** The newest hour posted was still under an hour old at download when
  read as UTC-6. BC has no such check: its file is days old, so only the row count (24 on 1 November) and
  unbroken hours support reading it as UTC-7.
- **HFED readings** may stand for the 15 minutes before or after their stamp. Not settled.

## Missing hours, 2007 to 25 December 2026
From `uv run python ingest/parse.py`. BC and Alberta: none. Ontario: 1 (1 May 2025, first hour).
Ontario zones: 36. Quebec, from 2019: 157, of which 96 on 9-12 September 2026, 41 on 21-23 June 2019
and 4 on 11 November 2019.

## Whose data, and on what terms
Checked on 2026-12-27. `data/` is never in git, but `tests/ingest/fixtures` holds short excerpts of real files (rows and
columns cut, values unchanged), because the hour-label checks only mean something on real demand. The `raw-live` branch
holds whole files from Hydro-Quebec's live feeds and one from BC Hydro.

| Source | Terms | How it was checked |
|---|---|---|
| AESO | Copying allowed for non-commercial, personal or educational use, if unmodified and with notices kept. The excerpts are cut down, so they may not fit this | [Legal page](https://www.aeso.ca/legal/), read |
| IESO | A limited licence to use and reproduce, with the notice below | [Terms of use](https://www.ieso.ca/en/Terms-of-Use), read |
| BC Hydro | Not confirmed. The [legal page](https://www.bchydro.com/siteinfo/legal.html) refuses automated readers. A search summary says permission is given case by case | Not read |
| Hydro-Quebec | CC BY-NC 4.0: credit, no commercial use | [Licence page](https://www.hydroquebec.com/documents-data/open-data/licence.html), from a search summary |
| Statistics Canada | Open licence, with credit | [Licence](https://www.statcan.gc.ca/en/reference/licence), read |
| Environment and Climate Change Canada | Not confirmed | Not read |

IESO's notice for the excerpts: Copyright © 2004-2026 Independent Electricity System Operator, all rights reserved. This
information is subject to the Terms of Use set out in the IESO's website (www.ieso.ca).
Adapted from Statistics Canada, High-frequency Electricity Data, 2026. This does not constitute an endorsement by Statistics Canada
of this product.

## Not collected yet
- Manitoba: the brief says it publishes no hourly demand. Not checked.
