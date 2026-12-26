"""Turn the saved result tables into a web page, an Excel workbook and CSV files for Tableau.

    uv run --group analysis python -m dashboard.build --results data/results --out data/dashboard
    uv run --group analysis python -m dashboard.build --results data/results_synthetic --out data/dashboard_synthetic

It computes nothing: every number is read from the tables analysis/run.py saved, whose label goes on every output.
"""
import argparse
from html import escape
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import LineChart, Reference
from openpyxl.chart.series import SeriesLabel
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from analysis.results import read_tables

NAMES = {"BC": "BC", "AB": "Alberta", "ON_EX_NW": "Ontario without Northwest"}
# Shaffer (2017), Table 2, model 4, as quoted in docs/PRIOR_ART.md. Effect of being on daylight time.
SHAFFER = {"BC": -1.27, "AB": 1.54}
SOURCES = [
    ("headline", "The effect on daily use, its range and the call, by the rule in ANALYSIS_PLAN.md",
     "mart_analysis_panel"),
    ("hourly", "The effect at each local hour, with the largest hourly effect in any fake year", "mart_analysis_panel"),
    ("profile", "Average demand by local hour, before and after the change date", "mart_analysis_panel"),
    ("fake_years", "The same estimate, pretending each earlier year was the change", "mart_analysis_panel"),
    ("checks", "The estimate again with a year, some hours or the comparison changed", "mart_analysis_panel"),
    ("synthetic_control", "A second method: a blend of Ontario zones and Quebec", "fct_load_hour, dim_weather"),
]


# ---- Excel ----

def workbook(tables, label, path):
    book = Workbook()
    about = book.active
    about.title = "About"
    rows = [["Did staying on daylight time change electricity use?"], [label], [],
            ["Sheet", "What it shows", "dbt model it comes from"], *map(list, SOURCES)]
    for row in rows:
        about.append(row)
    about["A1"].font = Font(bold=True, size=14)
    about["A2"].font = Font(bold=True, color="C00000")
    _header(about, 4)
    for column, width in zip("ABC", (20, 80, 26), strict=True):
        about.column_dimensions[column].width = width
    for name, _, _ in SOURCES:
        table = tables[name].drop(columns="data_label")
        sheet = book.create_sheet(name)
        sheet.append([label])
        sheet["A1"].font = Font(bold=True, color="C00000")
        sheet.append([c.replace("_", " ") for c in table.columns])
        for row in table.itertuples(index=False):
            sheet.append([None if pd.isna(v) else v for v in row])
        _header(sheet, 2)
        sheet.freeze_panes = "A3"
        for i, column in enumerate(table.columns, 1):
            longest = max([len(column), *table[column].astype(str).str.len().clip(upper=60)])
            sheet.column_dimensions[get_column_letter(i)].width = max(12, longest + 2)
            if table[column].dtype.kind == "f":
                for cell in sheet[get_column_letter(i)][2:]:
                    cell.number_format = "#,##0" if column == "load_mw" else "0.00"
    _hourly_chart(book["hourly"], tables["hourly"])
    book.save(path)


def _header(sheet, row):
    for cell in sheet[row]:
        cell.font, cell.fill = Font(bold=True), PatternFill("solid", fgColor="E7EDF5")


def _hourly_chart(sheet, hourly):
    chart = LineChart()
    chart.title, chart.y_axis.title, chart.x_axis.title = "Effect by local hour", "Percent", "Hour of day"
    chart.x_axis.delete = chart.y_axis.delete = False  # openpyxl hides both axes otherwise
    chart.x_axis.tickLblPos = "low"
    for i, region in enumerate(hourly["region"].unique()):
        first = 3 + 24 * i
        chart.add_data(Reference(sheet, min_col=3, min_row=first, max_row=first + 23))
        chart.series[i].tx = SeriesLabel(v=NAMES[region])
        chart.series[i].smooth = False
    chart.set_categories(Reference(sheet, min_col=2, min_row=3, max_row=26))
    chart.width, chart.height = 22, 10
    sheet.add_chart(chart, "G2")


# ---- Web page ----

W, H, LEFT, RIGHT, TOP, BOTTOM = 460, 250, 52, 12, 12, 34
CSS = """
:root{color-scheme:light dark;--bg:#fff;--ink:#191919;--soft:#666;--grid:#e4e4e4;--s1:#257de0;
--s2:#f47230;--band:#efefef}
@media(prefers-color-scheme:dark){:root{--bg:#191919;--ink:#efefef;--soft:#9c9c9c;--grid:#383838;--s1:#338ced;
--s2:#e76624;--band:#2a2a2a}}
body{background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,sans-serif;max-width:980px;
margin:0 auto;padding:24px 16px}
h1{font-size:26px;line-height:1.25;margin:0 0 8px}h2{font-size:19px;margin:40px 0 4px}h3{font-size:15px;margin:8px 0}
p{margin:4px 0 12px;max-width:68ch}.soft,.key{color:var(--soft);font-size:14px}
.label{border:1px solid var(--ink);padding:8px 12px;font-weight:600;margin:16px 0}
.row{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(400px,100%),1fr));gap:16px}
svg{width:100%;height:auto;display:block}svg text{fill:var(--soft);font-size:12px}.name{fill:var(--ink)}
.grid{stroke:var(--grid)}.zero{stroke:var(--soft)}.ref{stroke:var(--soft);stroke-width:1.5;stroke-dasharray:6 4}
.line{fill:none;stroke-width:2;stroke-linejoin:round}.hit{fill:transparent}.hit:hover{fill:var(--soft);fill-opacity:.15}
.swatch{display:inline-block;width:18px;height:3px;margin:0 6px 4px 14px;vertical-align:middle}
table{border-collapse:collapse;font-size:14px;margin:8px 0}td,th{padding:4px 12px 4px 0;text-align:left;
border-bottom:1px solid var(--grid);font-variant-numeric:tabular-nums}.scroll{overflow-x:auto}
#tip{position:fixed;display:none;background:var(--ink);color:var(--bg);padding:6px 10px;font-size:13px;
pointer-events:none;white-space:pre;border-radius:4px}
"""
SCRIPT = """
const tip=document.getElementById('tip');
document.addEventListener('pointermove',e=>{const t=e.target.dataset&&e.target.dataset.tip;
tip.style.display=t?'block':'none';if(!t)return;tip.textContent=t;
tip.style.left=Math.min(e.clientX+14,innerWidth-tip.offsetWidth-8)+'px';tip.style.top=(e.clientY+14)+'px'});
"""


def ticks(low, high, count=5):
    """Round numbers that cover low to high."""
    step = next(s * 10**e for e in range(-3, 6) for s in (1, 2, 5) if (high - low) / (s * 10**e) <= count)
    first = int(low // step)
    values = [first * step]
    while values[-1] < high:
        first += 1
        values.append(first * step)
    return [round(v, 6) for v in values]


def number(value):
    return f"{value:,.0f}" if abs(value) >= 100 else f"{value:g}"


def hour_chart(series, title, unit, limit=None, cover=()):
    """Lines over 24 local hours. series: [(name, colour, 24 values)]. limit draws a grey band around zero.

    cover: values the axis must also reach, so charts meant to be compared share one scale.
    """
    values = [v for _, _, line in series for v in line] + ([limit, -limit] if limit is not None else [])
    values += list(cover)
    marks = ticks(min(values), max(values))

    def x(hour):
        return LEFT + hour * (W - LEFT - RIGHT) / 23

    def y(value):
        return TOP + (marks[-1] - value) * (H - TOP - BOTTOM) / (marks[-1] - marks[0])

    out = [f'<svg viewBox="0 0 {W} {H}" role="img" aria-label="{escape(title)}, {escape(unit)} by local hour">']
    if limit is not None:
        out.append(f'<rect x="{LEFT}" y="{y(limit):.1f}" width="{W - LEFT - RIGHT}" '
                   f'height="{y(-limit) - y(limit):.1f}" fill="var(--band)"/>')
    for mark in marks:
        out.append(f'<line class="{"zero" if mark == 0 else "grid"}" x1="{LEFT}" x2="{W - RIGHT}" y1="{y(mark):.1f}" '
                   f'y2="{y(mark):.1f}"/><text x="{LEFT - 6}" y="{y(mark) + 4:.1f}" text-anchor="end">'
                   f'{number(mark)}</text>')
    out += [f'<text x="{x(h):.1f}" y="{H - 12}" text-anchor="middle">{h}:00</text>' for h in range(0, 24, 4)]
    for _, colour, line in series:
        points = " ".join(f"{x(h):.1f},{y(v):.1f}" for h, v in enumerate(line))
        out.append(f'<polyline class="line" stroke="var({colour})" points="{points}"/>')
    width = (W - LEFT - RIGHT) / 23
    for hour in range(24):
        text = "\n".join([f"{hour}:00"] + [f"{name}: {line[hour]:,.2f} {unit}" if abs(line[hour]) < 100
                                           else f"{name}: {line[hour]:,.0f} {unit}" for name, _, line in series])
        out.append(f'<rect class="hit" x="{x(hour) - width / 2:.1f}" y="{TOP}" width="{width:.1f}" '
                   f'height="{H - TOP - BOTTOM}" data-tip="{escape(text)}"/>')
    return f"<div><h3>{escape(title)}</h3>{''.join(out)}</svg></div>"


def dot_chart(rows, title):
    """One row per estimate. rows: [(name, colour, value, low, high)]; low and high may be None."""
    values = [v for _, _, *numbers in rows for v in numbers if v is not None] + [0]
    marks, width, left, step = ticks(min(values), max(values), 7), 760, 230, 24
    height = step * len(rows) + 34

    def x(value):
        return left + (value - marks[0]) * (width - left - 20) / (marks[-1] - marks[0])

    out = [f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}">']
    for mark in marks:
        out.append(f'<line class="{"zero" if mark == 0 else "grid"}" x1="{x(mark):.1f}" x2="{x(mark):.1f}" y1="4" '
                   f'y2="{height - 28}"/><text x="{x(mark):.1f}" y="{height - 10}" text-anchor="middle">'
                   f'{number(mark)}%</text>')
    for i, (name, colour, value, low, high) in enumerate(rows):
        y, text = 18 + step * i, f"{name}: {value:+.2f}%"
        out.append(f'<text class="name" x="{left - 14}" y="{y + 4}" text-anchor="end">{escape(name)}</text>')
        if low is not None:
            text += f"\nRange {low:+.2f}% to {high:+.2f}%"
            out.append(f'<line x1="{x(low):.1f}" x2="{x(high):.1f}" y1="{y}" y2="{y}" stroke="var({colour})" '
                       'stroke-width="2"/>')
        out.append(f'<circle cx="{x(value):.1f}" cy="{y}" r="5" fill="var({colour})" stroke="var(--bg)" '
                   'stroke-width="2"/>')
        out.append(f'<rect class="hit" x="{left}" y="{y - 12}" width="{width - left - 20}" height="24" '
                   f'data-tip="{escape(text)}"/>')
    return "".join(out) + "</svg>"


def cell(value):
    if pd.isna(value):
        return ""
    return f"{value:,.2f}" if isinstance(value, float) else str(value)


def html_table(table):
    head = "".join(f"<th>{escape(c.replace('_', ' '))}</th>" for c in table.columns)
    body = "".join("<tr>" + "".join(f"<td>{escape(cell(v))}</td>" for v in row) + "</tr>"
                   for row in table.itertuples(index=False))
    return f'<div class="scroll"><table><tr>{head}</tr>{body}</table></div>'


def page(tables, label):
    headline, hourly, profile = tables["headline"], tables["hourly"], tables["profile"]
    top = headline.iloc[0]
    estimates = [(top["scope"], "--s1", top["daily_pct"], top["low"], top["high"])]
    estimates += [(r.scope, "--s1", r.daily_pct, None, None) for r in headline.iloc[1:].itertuples()]
    estimates += [(f"{NAMES[r]}, 2017 paper", "--s2", v, None, None) for r, v in SHAFFER.items()]
    size = hourly["largest_fake_year_pct"].iloc[0]
    effects = "".join(hour_chart([("Effect", "--s1", list(rows["pct"]))], NAMES[region], "%", size, hourly["pct"])
                      for region, rows in hourly.groupby("region", sort=False))
    days = []
    for region, name in NAMES.items():
        for years in profile["years"].unique():
            rows = profile[(profile["region"] == region) & (profile["years"] == years)]
            lines = [(p, c, list(rows.loc[rows["period"] == p, "load_mw"])) for p, c in
                     (("Before", "--s1"), ("After", "--s2"))]
            days.append(hour_chart(lines, f"{name}, {years.lower()}", "MW"))
    fakes = [(str(r.year), "--s1", r.daily_pct, None, None) for r in tables["fake_years"].itertuples()]
    fakes.append(("2026, the real change", "--s2", top["daily_pct"], None, None))
    data = "".join(f"<h3>{name}</h3><p class='soft'>{text}. From <code>{model}</code>.</p>"
                   + html_table(tables[name].drop(columns="data_label")) for name, text, model in SOURCES)
    return f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Last clock change</title><style>{CSS}</style>
<h1>Did staying on daylight time change electricity use in BC and Alberta?</h1>
<div class="label">{escape(label)}</div>
<p><b>{escape(str(top["verdict"]))}.</b> Estimated change in daily use: {top["daily_pct"]:+.2f}%,
range {top["low"]:+.2f}% to {top["high"]:+.2f}%, p = {top["p_value"]:.2f}.</p>
<h2>The estimate, next to a 2017 prediction</h2>
<p class="key"><span class="swatch" style="background:var(--s1)"></span>This project
<span class="swatch" style="background:var(--s2)"></span>Shaffer (2017), main model</p>
{dot_chart(estimates, "Change in daily electricity use")}
<h2>Effect by hour of the local day</h2>
<p class="soft">Percent change. Inside the grey band, 2026 is no more extreme than the fake years were.</p>
<div class="row">{effects}</div>
<h2>An average day, before and after the change date</h2>
<p class="soft">Megawatts. These are plain averages: autumn weather moves them too. Each chart has
its own scale, which doesn't start at zero.</p>
<p class="key"><span class="swatch" style="background:var(--s1)"></span>Before
<span class="swatch" style="background:var(--s2)"></span>After</p>
<div class="row">{"".join(days)}</div>
<h2>Fake years</h2>
<p class="soft">The same estimate, pretending each earlier year was the change.</p>
{dot_chart(fakes, "Estimate for each fake year and for 2026")}
<h2>All the numbers</h2><details><summary>Show the tables</summary>{data}</details>
<div id="tip"></div><script>{SCRIPT}</script></html>
"""


def build(results, out):
    tables, label = read_tables(results)
    out = Path(out)
    (out / "tableau").mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(page(tables, label), encoding="utf-8", newline="\n")
    workbook(tables, label, out / "last_clock_change.xlsx")
    for name, table in tables.items():
        table.to_csv(out / "tableau" / f"{name}.csv", index=False, lineterminator="\n")
    print(f"wrote {out}: {label}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--results", required=True)
    parser.add_argument("--out", required=True)
    options = parser.parse_args()
    build(options.results, options.out)
