"""Derive clock_rule.csv and holiday.csv from pinned packages, so neither is typed by hand."""
import csv
import re
import zoneinfo
from datetime import datetime, timedelta, timezone
from pathlib import Path

import holidays
import tzdata

SEEDS = Path(__file__).resolve().parents[1] / "seeds"
ZONES = {
    "BC": "America/Vancouver", "AB": "America/Edmonton", "ON": "America/Toronto", "QC": "America/Montreal",
    # The Central Time part of the Northwest zone, the part that stopped changing clocks.
    # tzdata has no separate zone for it: Rainy River and Kenora follow Winnipeg.
    "ON_NORTHWEST": "America/Rainy_River",
}
# BC's one-off day for the Queen's funeral closed government offices; it wasn't a statutory holiday.
NOT_STATUTORY = "Funeral"


def clock_rules():
    release = re.fullmatch(r"(\d{4})([a-z])", tzdata.IANA_VERSION)
    if (int(release[1]), release[2]) < (2026, "e"):
        raise SystemExit(f"tzdata {tzdata.IANA_VERSION} is older than 2026e and lacks the 2026 changes")
    zoneinfo.reset_tzpath([])  # ignore the operating system's copy; use the pinned package
    start, end = datetime(2001, 1, 1, tzinfo=timezone.utc), datetime(2028, 1, 2, tzinfo=timezone.utc)
    for region, name in ZONES.items():
        zone, periods, t = zoneinfo.ZoneInfo(name), [], start
        while t < end:
            local = t.astimezone(zone)
            rule = (int(local.utcoffset() / timedelta(hours=1)), local.tzname())
            if not periods or periods[-1][1] != rule:
                periods.append((t, rule))
            t += timedelta(hours=1)
        for (a, rule), b in zip(periods, [p[0] for p in periods[1:]] + [end]):
            yield [region, name, f"{a:%Y-%m-%d %H:%M:%S}", f"{b:%Y-%m-%d %H:%M:%S}", *rule, tzdata.IANA_VERSION]


def statutory_holidays():
    for province in ("BC", "AB", "ON", "QC"):
        days = holidays.country_holidays("CA", subdiv=province, years=range(2001, 2028), observed=False)
        for day, name in sorted(days.items()):
            if NOT_STATUTORY not in name:
                yield [province, day.isoformat(), name]


def write(name, header, rows):
    with (SEEDS / name).open("w", newline="", encoding="utf-8") as f:
        csv.writer(f, lineterminator="\n").writerows([header, *rows])


def main():
    write("clock_rule.csv", ["clock_region", "tz_name", "valid_from_utc", "valid_to_utc", "utc_offset_hours",
                             "abbreviation", "tzdata_release"], clock_rules())
    write("holiday.csv", ["province", "holiday_date", "holiday_name"], statutory_holidays())


if __name__ == "__main__":
    main()
