"""Cut small pieces out of data/raw into tests/ingest/fixtures, laid out like a raw folder.
The output is ignored by git, because some operators' terms may not allow sharing it.

    uv run --with xlwt==1.3.0 python tests/ingest/make_fixtures.py

Values, labels and header rows are the source's own; only the number of rows and unused columns shrink.
Nothing from November 2026 or later goes in.
"""
import csv
import hashlib
import sys
from pathlib import Path

import pandas as pd
import xlrd
import xlwt

ROOT = Path(__file__).resolve().parents[2]
RAW, OUT = ROOT / "data" / "raw", Path(__file__).with_name("fixtures")
WINTER_2019 = [("2019-02-22", "2019-03-25"), ("2019-10-19", "2019-12-23")]
# Two days around each clock change, one file per BC layout
BC = {2001: [("2001-04-01", "2001-04-02"), ("2001-10-27", "2001-10-29")],
      2007: [("2007-03-10", "2007-03-12"), ("2007-11-03", "2007-11-05")],
      2012: [("2012-03-10", "2012-03-12"), ("2012-11-03", "2012-11-05")],
      2015: [("2015-03-07", "2015-03-09"), ("2015-10-31", "2015-11-02")],
      2018: [("2018-03-10", "2018-03-12"), ("2018-11-03", "2018-11-05")],
      2019: WINTER_2019,
      2020: [("2020-02-15", "2020-02-18"), ("2020-03-07", "2020-03-09"), ("2020-10-31", "2020-11-02")],
      2025: [("2025-03-08", "2025-03-10"), ("2025-11-01", "2025-11-03")]}


def wanted(days, ranges):
    return days.map(lambda d: any(a <= d <= b for a, b in ranges))


def cut_xls(src, dst, ranges):
    old = xlrd.open_workbook(src)
    sheet, new = old.sheet_by_index(0), xlwt.Workbook()
    page, dates, n = new.add_sheet(sheet.name[:31]), xlwt.easyxf(num_format_str="MM/DD/YYYY"), 0
    for i in range(sheet.nrows):
        cell = sheet.cell(i, 0)
        when = xlrd.xldate_as_datetime(cell.value, old.datemode) if cell.ctype == xlrd.XL_CELL_DATE else \
            pd.to_datetime(str(cell.value), format="%m/%d/%Y", errors="coerce")
        if pd.isna(when) or any(a <= f"{when:%Y-%m-%d}" <= b for a, b in ranges):
            for j, c in enumerate(sheet.row(i)[:3]):
                page.write(n, j, c.value, *([dates] if c.ctype == xlrd.XL_CELL_DATE else []))
            n += 1
    new.save(str(dst))


def cut_csv(src, dst, ranges, day, header, sep=",", columns=None, encoding="utf-8-sig"):
    lines = src.read_text(encoding=encoding).splitlines()
    head, body = lines[:header], pd.Series(lines[header:])
    body = body[wanted(day(body), ranges)]
    if columns:
        keep = [i for i, c in enumerate(head[-1].split(sep)) if c in columns]
        short = lambda x: sep.join(next(csv.reader([x], delimiter=sep))[i] for i in keep)  # noqa: E731
        head, body = [short(head[-1])], body.map(short)
    dst.write_text("\n".join([*head, *body]) + "\n", encoding="utf-8", newline="\n")


def main():
    with open(RAW / "manifest.csv", newline="", encoding="utf-8") as f:
        manifest = {r["name"]: r for r in csv.DictReader(f) if r["result"] == "new"}
    first10 = lambda s: s.str[:10]  # noqa: E731
    aeso_day = lambda s: s.str[7:11] + "-" + s.str[1:3] + "-" + s.str[4:6]  # noqa: E731
    jobs = [(f"bch_{y}", cut_xls, (r,)) for y, r in BC.items()]
    jobs += [("aeso_2019", cut_csv, (WINTER_2019, aeso_day, 5)),
             ("ieso_demand_2019", cut_csv, (WINTER_2019, first10, 4)),
             ("ieso_zonal_2019", cut_csv, (WINTER_2019, first10, 4)),
             ("ieso_zonal_2016", cut_csv, ([("2016-10-30", "2016-11-01")], first10, 4)),
             ("ieso_zonal_2017", cut_csv, ([("2017/03/01", "2017/03/02")], first10, 4)),
             ("hq_history", cut_csv, ([*WINTER_2019, ("2021-12-31", "2022-01-01"), ("2022-12-31", "2023-01-01"),
                                       ("2025-12-31", "2026-01-01")], first10, 1, ";")),
             ("hfed_qc_2026_01", cut_csv, ([("2026-01-01", "2026-01-31")], lambda s: s.str.extract(
                 r"DEMAND,Demand,(.{10})")[0].fillna(""), 1, ",", ["ENERGY_FLOWS", "TIME_PERIOD", "OBS_VALUE"]))]
    for sid, year in (("1108447", 2012), ("1108447", 2013), ("1108395", 2013), ("1108395", 2014)):
        ranges = [(f"{year}-06-01", f"{year}-06-30")]
        utc_day = lambda s: s.str.split(",").str[4].str[:10]  # noqa: E731
        jobs.append((f"eccc_bc_vancouver_{sid}_{year}", cut_csv, (ranges, utc_day, 1)))
    rows = []
    for name, cut, args in jobs:
        row = manifest[name]
        dst = OUT / name / f"sample{Path(row['path']).suffix}"
        dst.parent.mkdir(parents=True, exist_ok=True)
        cut(RAW / row["path"], dst, *args)
        rows.append({**row, "path": dst.relative_to(OUT).as_posix(), "bytes": dst.stat().st_size,
                     "sha256": hashlib.sha256(dst.read_bytes()).hexdigest()})
    with open(OUT / "manifest.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    sys.exit(main())
