"""Turn the saved result tables into a web page, an Excel workbook and CSV files for Tableau.

    uv run --group analysis python -m dashboard.build --results data/results --out data/dashboard
    uv run --group analysis python -m dashboard.build --results data/results_synthetic --out data/dashboard_synthetic

It computes nothing beyond counting how many fake years are at least as large as 2026: every other number is read
from the tables analysis/run.py saved, whose label goes on every output.
"""
import argparse
import re
from html import escape
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import LineChart, Reference
from openpyxl.chart.series import SeriesLabel
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from analysis.results import read_tables
from analysis.synthetic import LABEL as SYNTHETIC_LABEL

NAMES = {"BC": "BC", "AB": "Alberta", "ON_EX_NW": "Ontario without Northwest"}
# Shaffer (2017), Table 2, model 4, as quoted in docs/PRIOR_ART.md. Effect of being on daylight time.
SHAFFER = {"BC": -1.27, "AB": 1.54}
REPO_URL = "https://github.com/vtalla-hq/last-clock-change-study"
PLAN_URL = f"{REPO_URL}/blob/main/ANALYSIS_PLAN.md"
SOURCES = [
    ("headline", "The effect on daily use, its range and the call, by the rule in ANALYSIS_PLAN.md",
     "mart_analysis_panel"),
    ("hourly", "The effect at each local hour, with the largest hourly effect in any fake year", "mart_analysis_panel"),
    ("profile", "Average demand by local hour, before and after the change date", "mart_analysis_panel"),
    ("fake_years", "The same estimate, pretending each earlier year was the change", "mart_analysis_panel"),
    ("checks", "The estimate again with a year, some hours or the comparison changed", "mart_analysis_panel"),
    ("synthetic_control", "A second method: a blend of Ontario zones and Quebec", "fct_load_hour, dim_weather"),
]
# Third entry in docs/RESULTS.md, from `python -m analysis.run past`: how large these get when nothing happened.
ORDINARY = {"before": 4.55, "quebec": 2.53, "blend_bc": -3.50, "blend_ab": -2.76, "found": 2.80}
# Fifth entry: the unplanned check with fewer earlier years, {first year used: estimate}.
RECENT = {2016: 1.28, 2022: 2.23}
LEAVE_ONE_OUT = re.compile(r"^Without (\d{4})$")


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
                for cell_obj in sheet[get_column_letter(i)][2:]:
                    cell_obj.number_format = "#,##0" if column == "load_mw" else "0.00"
    _hourly_chart(book["hourly"], tables["hourly"])
    book.save(path)


def _header(sheet, row):
    for cell_obj in sheet[row]:
        cell_obj.font, cell_obj.fill = Font(bold=True), PatternFill("solid", fgColor="E7EDF5")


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

CSS = """
:root{color-scheme:light dark;--bg:#f6f8fa;--surface:#ffffff;--ink:#111b27;--muted:#475666;--rule:#d4dde6;
--band:#e5edf5;--dusk:#c45f08;--dusk-ink:#9a4800;--blue:#195591;--notice-bg:#fff3d1;
--notice-border:#b35900;--notice-ink:#5c2d00}
@media(prefers-color-scheme:dark){:root{--bg:#101720;--surface:#16202c;--ink:#e9eff5;--muted:#9cb0c4;
--rule:#283748;--band:#1f2f41;--dusk:#f0a13a;--dusk-ink:#f5b556;--blue:#72b2f2;
--notice-bg:#2e2009;--notice-border:#e59b32;--notice-ink:#fde6b8}}
*{box-sizing:border-box}
html{background:var(--bg);color:var(--ink);-webkit-text-size-adjust:100%}
body{margin:0;font:16px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;
color:var(--ink);background:var(--bg)}
.skip{position:absolute;left:-9999px;top:0;background:var(--ink);color:var(--bg);padding:8px 14px;font-weight:600;
text-decoration:none;z-index:20}
.skip:focus-visible{left:12px;top:12px}
.wrap{max-width:860px;margin:0 auto;padding:28px 18px 64px}
a{color:var(--blue);text-underline-offset:3px}
a:hover{color:var(--ink)}
a:focus-visible,summary:focus-visible,.scroll:focus-visible{outline:2px solid var(--blue);outline-offset:2px}
.banner-synthetic{background:var(--notice-bg);color:var(--notice-ink);border:1px solid var(--notice-border);
border-left:4px solid var(--notice-border);border-radius:4px;padding:10px 14px;margin:0 0 22px;font-size:15px}
.banner-synthetic strong{font-weight:700}
h1{font-size:clamp(1.7rem,3.4vw,2.25rem);line-height:1.18;letter-spacing:-0.02em;margin:0 0 16px;
max-width:26ch;text-wrap:balance}
h2{font-size:1.25rem;line-height:1.25;letter-spacing:-0.015em;margin:44px 0 8px;
text-wrap:balance;scroll-margin-top:20px}
h3{font-size:1rem;line-height:1.3;margin:22px 0 6px}
p{margin:0 0 12px;max-width:66ch}
.answer{border-left:4px solid var(--muted);padding:2px 0 2px 16px;margin:0 0 14px}
.answer.is-found{border-left-color:var(--dusk)}
.answer.is-none{border-left-color:var(--blue)}
.answer p{font-size:clamp(1.03rem,1.6vw,1.15rem);line-height:1.55;margin:0 0 6px;max-width:62ch}
.answer .provinces{font-size:14px;color:var(--muted);margin:0;font-variant-numeric:tabular-nums}
.data-line{font-size:13.5px;color:var(--muted);margin:0 0 24px;overflow-wrap:anywhere}
.muted,.key,figcaption{color:var(--muted);font-size:14px}
.key{display:flex;flex-wrap:wrap;gap:8px 18px;align-items:center;margin:0 0 10px}
.key-item{display:inline-flex;align-items:center;gap:7px}
.swatch{display:inline-block;width:12px;height:12px;border-radius:50%;flex:none}
.swatch-band{display:inline-block;width:16px;height:10px;border-radius:2px;background:var(--band);
border:1px solid var(--rule);flex:none}
.swatch-diamond{display:inline-block;width:10px;height:10px;transform:rotate(45deg);flex:none}
figure{margin:0}
.chart-box{background:var(--surface);border:1px solid var(--rule);border-radius:6px;padding:14px 12px 10px}
figcaption{margin:8px 0 0;line-height:1.5;max-width:72ch}
.hour-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(360px,100%),1fr));gap:16px}
svg{width:100%;height:auto;display:block;overflow:hidden}
svg text{fill:var(--muted);font-size:12.5px;font-variant-numeric:tabular-nums}
.hour-grid svg text{font-size:14.5px}
.svg-ink{fill:var(--ink)}.svg-dusk{fill:var(--dusk-ink);font-weight:700;font-size:13.5px}
.svg-bold{fill:var(--ink);font-weight:600}
.svg-halo{paint-order:stroke;stroke:var(--surface);stroke-width:4px;stroke-linejoin:round}
.grid{stroke:var(--rule);stroke-width:1}.zero{stroke:var(--muted);stroke-width:1.25}
.line{fill:none;stroke-width:2.25;stroke-linejoin:round;stroke-linecap:round}
.hit{fill:transparent;touch-action:manipulation}
@media(hover:hover) and (pointer:fine){.hit:hover{fill:var(--muted);fill-opacity:0.12}}
.scroll{overflow-x:auto;max-width:100%;border-radius:4px}
table{border-collapse:collapse;width:100%;font-size:14px;margin:6px 0 12px}
th,td{padding:7px 12px 7px 0;text-align:left;border-bottom:1px solid var(--rule);vertical-align:top;
font-variant-numeric:tabular-nums}
th{font-weight:600;color:var(--ink)}
td.num,th.num{text-align:right;white-space:nowrap}
td.weights{overflow-wrap:anywhere;word-break:break-word;font-size:13px;line-height:1.45}
.loo-grid{list-style:none;padding:0;margin:8px 0 16px;display:grid;
grid-template-columns:repeat(auto-fill,minmax(142px,1fr));gap:4px 14px}
.loo-grid li{display:flex;justify-content:space-between;gap:8px;padding:5px 4px;border-bottom:1px solid var(--rule);
font-size:13.5px;font-variant-numeric:tabular-nums;white-space:nowrap}
.loo-year{color:var(--muted)}.loo-val{font-weight:500;color:var(--ink)}
.limits{padding-left:20px;margin:6px 0 16px;max-width:66ch}
.limits li{margin:0 0 6px}
.links{display:flex;flex-wrap:wrap;gap:6px 16px;padding:0;margin:8px 0 14px;list-style:none;font-size:14.5px}
.csv-list{display:flex;flex-wrap:wrap;gap:4px 12px;align-items:baseline;font-size:14px;color:var(--muted);
margin:0 0 14px;line-height:1.6}
.csv-list a{white-space:nowrap}
.credits{font-size:13.5px;color:var(--muted);margin:14px 0 0;padding-top:12px;border-top:1px solid var(--rule)}
details{margin-top:8px;border-top:1px solid var(--rule);padding-top:10px}
summary{cursor:pointer;font-weight:600;color:var(--blue);display:inline-block;padding:4px 2px;
touch-action:manipulation}
summary:hover{color:var(--ink)}
code{font-family:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;font-size:0.9em}
#tip{position:fixed;display:none;background:var(--ink);color:var(--bg);padding:6px 10px;font-size:13px;
pointer-events:none;white-space:pre;border-radius:4px;z-index:30;font-variant-numeric:tabular-nums}
@media(max-width:560px){svg text,.hour-grid svg text{font-size:16px}.svg-dusk{font-size:18px}}
@media(max-width:440px){.wrap{padding:20px 14px 48px}.chart-box{padding:10px 8px 8px}}
"""

SCRIPT = """
(()=>{
const mark=document.getElementById('mark-2026');
if(mark&&!matchMedia('(prefers-reduced-motion: reduce)').matches&&typeof mark.animate==='function'){
  const dx=Number(mark.dataset.dx||0);
  mark.animate(
    [{transform:`translate(${dx}px,-8px)`},{transform:'translate(0px,0px)'}],
    {duration:380,easing:'cubic-bezier(0.23,1,0.32,1)',fill:'backwards'}
  );
}
const tip=document.getElementById('tip');
if(!tip)return;
const hide=()=>{tip.style.display='none'};
document.addEventListener('pointermove',e=>{
  const t=e.target&&e.target.dataset&&e.target.dataset.tip;
  if(!t){hide();return;}
  tip.textContent=t;
  tip.style.display='block';
  const left=Math.max(8,Math.min(e.clientX+14,innerWidth-tip.offsetWidth-8));
  const top=Math.max(8,Math.min(e.clientY+14,innerHeight-tip.offsetHeight-8));
  tip.style.left=left+'px';
  tip.style.top=top+'px';
});
document.addEventListener('pointerdown',e=>{if(!e.target||!e.target.dataset||!e.target.dataset.tip)hide();});
window.addEventListener('scroll',hide,{passive:true});
})();
"""


def ticks(low, high, count=5):
    """Round numbers that cover low to high."""
    if high <= low:
        low, high = low - 1, high + 1
    step = next(s * 10**e for e in range(-3, 6) for s in (1, 2, 5) if (high - low) / (s * 10**e) <= count)
    first = int(low // step)
    values = [first * step]
    while values[-1] < high:
        first += 1
        values.append(first * step)
    return [round(v, 6) for v in values]


def number(value):
    return f"{value:,.0f}" if abs(value) >= 100 else f"{value:g}"


def signed_pct(value):
    return f"{value:+.2f}%"


def count_at_least(fake_years, real_pct):
    return int((fake_years["daily_pct"].abs() >= abs(real_pct)).sum())


def answer_block(headline, fake_years):
    top = headline.iloc[0]
    pct, low, high, p = float(top["daily_pct"]), float(top["low"]), float(top["high"]), float(top["p_value"])
    call = str(top["verdict"])
    n_fake = len(fake_years)
    as_large = count_at_least(fake_years, pct)
    if call == "Effect found":
        cls = "is-found"
        body = (
            f"<strong>Effect found.</strong> Daily electricity use changed by {signed_pct(pct)} across BC and Alberta "
            f"(range {signed_pct(low)} to {signed_pct(high)}, p = {p:.2f}). "
            f"No ordinary year among the {n_fake} earlier years showed a shift as large."
        )
    elif call == "No meaningful effect":
        cls = "is-none"
        body = (
            f"<strong>No meaningful effect.</strong> Daily electricity use changed by {signed_pct(pct)} across BC and "
            f"Alberta, and the range from {signed_pct(low)} to {signed_pct(high)} stays inside one percent either way "
            f"(p = {p:.2f})."
        )
    elif call == "Too early to tell":
        cls = "is-unclear"
        body = (
            f"<strong>Too early to tell.</strong> The best estimate for BC and Alberta is a change of "
            f"{signed_pct(pct)} in daily use, but the range runs from {signed_pct(low)} to {signed_pct(high)} "
            f"(p = {p:.2f}). "
            f"Ordinary years move about this much on their own: {as_large} of {n_fake} earlier years shifted at least "
            f"as far."
        )
    else:
        cls = "is-unclear"
        body = (
            f"<strong>{escape(call)}.</strong> Daily electricity use changed by {signed_pct(pct)} across BC and "
            f"Alberta (range {signed_pct(low)} to {signed_pct(high)}, p = {p:.2f})."
        )
    extras = [f"{escape(str(r.scope))} {signed_pct(float(r.daily_pct))}" for r in headline.iloc[1:].itertuples()]
    prov_html = f'<p class="provinces">By province: {", ".join(extras)}.</p>' if extras else ""
    return f'<div class="answer {cls}"><p>{body}</p>{prov_html}</div>'


def placebo_chart(fake_years, top):
    """2026 placed among the 19 ordinary years on one horizontal percent axis."""
    real_pct, low, high = float(top["daily_pct"]), float(top["low"]), float(top["high"])
    fakes = [(int(r.year), float(r.daily_pct)) for r in fake_years.itertuples()]
    fake_vals = [v for _, v in fakes]
    all_vals = fake_vals + [real_pct, low, high, 0.0]
    marks = ticks(min(all_vals), max(all_vals), count=6)

    w, h, left, right = 540, 232, 30, 30
    axis_y, crowd_y, real_y = 180, 134, 64

    def x(val):
        return left + (val - marks[0]) * (w - left - right) / (marks[-1] - marks[0])

    # Place ordinary-year dots in non-overlapping horizontal beeswarm lanes.
    placed = []
    lanes = (0, -14, 14, -28, 28)
    for yr, val in sorted(fakes, key=lambda item: item[1]):
        px = x(val)
        chosen = crowd_y
        for dy in lanes:
            py = crowd_y + dy
            if all((px - ox) ** 2 + (py - oy) ** 2 >= 13.5 ** 2 for _, _, ox, oy in placed):
                chosen = py
                break
        placed.append((yr, val, px, chosen))

    min_yr, min_v = min(fakes, key=lambda item: item[1])
    max_yr, max_v = max(fakes, key=lambda item: item[1])
    n_fake = len(fakes)
    yr_first, yr_last = min(y for y, _ in fakes), max(y for y, _ in fakes)
    as_large = count_at_least(fake_years, real_pct)

    rx = x(real_pct)
    dx_from_zero = x(0.0) - rx
    # Keep the 2026 callout label safely inside the SVG width.
    if rx < left + 95:
        label_anchor, label_x = "start", max(left, rx - 6)
    elif rx > w - right - 95:
        label_anchor, label_x = "end", min(w - right, rx + 6)
    else:
        label_anchor, label_x = "middle", rx

    aria = (
        f"2026 estimate ({signed_pct(real_pct)}, range {signed_pct(low)} to {signed_pct(high)}) compared with "
        f"{n_fake} ordinary years from {yr_first} to {yr_last}, which span {signed_pct(min_v)} in {min_yr} to "
        f"{signed_pct(max_v)} in {max_yr}."
    )
    out = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{escape(aria)}">']

    # Vertical grid lines and zero axis start below the 2026 header labels.
    for mark in marks:
        mx = x(mark)
        cls = "zero" if mark == 0 else "grid"
        out.append(f'<line class="{cls}" x1="{mx:.1f}" x2="{mx:.1f}" y1="52" y2="{axis_y}"/>')
        txt_cls = ' class="svg-bold"' if mark == 0 else ""
        tick_lbl = f"+{number(mark)}%" if mark > 0 else f"{number(mark)}%"
        out.append(f'<text{txt_cls} x="{mx:.1f}" y="{axis_y + 18}" text-anchor="middle">{tick_lbl}</text>')
    out.append(f'<line class="grid" x1="{left}" x2="{w - right}" y1="{axis_y}" y2="{axis_y}"/>')
    out.append(
        f'<text x="{w / 2:.1f}" y="{h - 6}" text-anchor="middle">Estimated change in daily electricity use (%)</text>'
    )

    # Shaded span of the ordinary years.
    span_x1, span_x2 = x(min_v), x(max_v)
    out.append(
        f'<rect x="{span_x1:.1f}" y="{crowd_y - 32}" width="{max(2.0, span_x2 - span_x1):.1f}" height="64" '
        f'rx="4" fill="var(--band)"/>'
    )
    out.append(
        f'<text class="svg-halo" x="{left}" y="{crowd_y - 39}" text-anchor="start">'
        f'{n_fake} ordinary years ({yr_first} to {yr_last})</text>'
    )

    # Label the outer bounds of the ordinary crowd without colliding.
    if span_x2 - span_x1 >= 100:
        out.append(
            f'<text class="svg-halo" x="{span_x1:.1f}" y="{crowd_y + 43}" text-anchor="start">'
            f'{min_yr}: {signed_pct(min_v)}</text>'
        )
        out.append(
            f'<text class="svg-halo" x="{span_x2:.1f}" y="{crowd_y + 43}" text-anchor="end">'
            f'{max_yr}: {signed_pct(max_v)}</text>'
        )

    # Ordinary-year dots.
    for yr, val, px, py in placed:
        tip = f"{yr} (ordinary year): {signed_pct(val)}"
        out.append(
            f'<circle cx="{px:.1f}" cy="{py:.1f}" r="5.5" fill="var(--blue)" fill-opacity="0.78" '
            f'stroke="var(--surface)" stroke-width="1.5" data-tip="{escape(tip)}"/>'
        )

    # 2026 mark, range whisker, and stem (single motion moment via JS/WAAPI).
    real_tip = f"2026: {signed_pct(real_pct)}\nRange {signed_pct(low)} to {signed_pct(high)}"
    out.append(f'<g id="mark-2026" data-dx="{dx_from_zero:.1f}">')
    out.append(
        f'<line x1="{rx:.1f}" x2="{rx:.1f}" y1="{real_y}" y2="{crowd_y + 32}" '
        f'stroke="var(--dusk)" stroke-width="2" stroke-dasharray="4 3"/>'
    )
    out.append(
        f'<line x1="{x(low):.1f}" x2="{x(high):.1f}" y1="{real_y}" y2="{real_y}" '
        f'stroke="var(--dusk)" stroke-width="3" stroke-linecap="round"/>'
    )
    for bound in (low, high):
        bx = x(bound)
        out.append(
            f'<line x1="{bx:.1f}" x2="{bx:.1f}" y1="{real_y - 5}" y2="{real_y + 5}" '
            f'stroke="var(--dusk)" stroke-width="2"/>'
        )
    out.append(
        f'<circle cx="{rx:.1f}" cy="{real_y}" r="7.5" fill="var(--dusk)" '
        f'stroke="var(--surface)" stroke-width="2.5" data-tip="{escape(real_tip)}"/>'
    )
    out.append(
        f'<text class="svg-dusk svg-halo" x="{label_x:.1f}" y="16" text-anchor="{label_anchor}">'
        f'2026: {signed_pct(real_pct)}</text>'
    )
    out.append(
        f'<text class="svg-halo" x="{label_x:.1f}" y="38" text-anchor="{label_anchor}">'
        f'range {signed_pct(low)} to {signed_pct(high)}</text>'
    )
    out.append("</g></svg>")

    caption = (
        f"Ordinary years from {yr_first} to {yr_last} ranged from {signed_pct(min_v)} ({min_yr}) to "
        f"{signed_pct(max_v)} ({max_yr}). The 2026 estimate is {signed_pct(real_pct)} "
        f"(range {signed_pct(low)} to {signed_pct(high)}), with {as_large} of {n_fake} ordinary years "
        f"at least as large."
    )
    return f'<figure><div class="chart-box">{"".join(out)}</div><figcaption>{escape(caption)}</figcaption></figure>'


def hour_chart(values, title, limit, cover):
    """24-hour effect curve for one province with the fake-year band."""
    w, h, left, right, top_m, bottom = 460, 234, 52, 24, 16, 30
    all_vals = list(values) + [limit, -limit] + list(cover)
    marks = ticks(min(all_vals), max(all_vals), count=5)

    def x(hour):
        return left + hour * (w - left - right) / 23

    def y(val):
        return top_m + (marks[-1] - val) * (h - top_m - bottom) / (marks[-1] - marks[0])

    min_h = min(range(len(values)), key=lambda i: values[i])
    max_h = max(range(len(values)), key=lambda i: values[i])
    aria = (
        f"{title}, percent change by local clock hour. Fake-year band is plus or minus {limit:.2f}%. "
        f"Lowest hour is {min_h}:00 at {signed_pct(values[min_h])}; highest hour is {max_h}:00 at "
        f"{signed_pct(values[max_h])}."
    )
    out = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{escape(aria)}">']
    out.append(
        f'<rect x="{left}" y="{y(limit):.1f}" width="{w - left - right}" '
        f'height="{max(0.0, y(-limit) - y(limit)):.1f}" fill="var(--band)"/>'
    )
    for bound in (limit, -limit):
        out.append(
            f'<line x1="{left}" x2="{w - right}" y1="{y(bound):.1f}" y2="{y(bound):.1f}" '
            f'stroke="var(--rule)" stroke-dasharray="3 3"/>'
        )
    for mark in marks:
        cls = "zero" if mark == 0 else "grid"
        lbl = f"+{number(mark)}" if mark > 0 else number(mark)
        out.append(
            f'<line class="{cls}" x1="{left}" x2="{w - right}" y1="{y(mark):.1f}" y2="{y(mark):.1f}"/>'
            f'<text x="{left - 7}" y="{y(mark) + 4:.1f}" text-anchor="end">{lbl}%</text>'
        )

    axis_y = h - bottom
    for hour in (0, 6, 12, 18, 23):
        out.append(f'<text x="{x(hour):.1f}" y="{axis_y + 24}" text-anchor="middle">{hour}:00</text>')

    points = " ".join(f"{x(hr):.1f},{y(val):.1f}" for hr, val in enumerate(values))
    out.append(f'<polyline class="line" stroke="var(--dusk)" points="{points}"/>')

    # Direct dots on trough and peak hours.
    for hr in (min_h, max_h):
        out.append(
            f'<circle cx="{x(hr):.1f}" cy="{y(values[hr]):.1f}" r="4" fill="var(--dusk)" '
            f'stroke="var(--surface)" stroke-width="1.5"/>'
        )

    step_w = (w - left - right) / 23
    for hr, val in enumerate(values):
        tip = f"{title}, {hr}:00\nEffect: {signed_pct(val)}\nFake-year band: ±{limit:.2f}%"
        out.append(
            f'<rect class="hit" x="{x(hr) - step_w / 2:.1f}" y="{top_m}" width="{step_w:.1f}" '
            f'height="{h - top_m - bottom}" data-tip="{escape(tip)}"/>'
        )
    out.append("</svg>")

    cap = (
        f"Lowest at {min_h}:00 ({signed_pct(values[min_h])}), "
        f"highest at {max_h}:00 ({signed_pct(values[max_h])})."
    )
    return (
        f'<figure><h3>{escape(title)}</h3><div class="chart-box">{"".join(out)}</div>'
        f'<figcaption>{escape(cap)}</figcaption></figure>'
    )


def shaffer_chart(headline):
    """This study's daily estimates next to Shaffer (2017). Only the average carries a range."""
    top = headline.iloc[0]
    by_scope = {str(r.scope): float(r.daily_pct) for r in headline.iloc[1:].itertuples()}
    rows = [
        ("Average, this study", "study", float(top["daily_pct"]), float(top["low"]), float(top["high"])),
    ]
    for code, name in (("BC", NAMES["BC"]), ("AB", NAMES["AB"])):
        if name in by_scope:
            rows.append((f"{name}, this study", "study", by_scope[name], None, None))
        rows.append((f"{name}, Shaffer (2017)", "shaffer", SHAFFER[code], None, None))

    vals = [v for _, _, *nums in rows for v in nums if v is not None] + [0.0]
    marks = ticks(min(vals), max(vals), count=6)
    w, left, right_col, step = 520, 188, 74, 34
    plot_right = w - right_col
    h = step * len(rows) + 46

    def x(val):
        return left + (val - marks[0]) * (plot_right - left) / (marks[-1] - marks[0])

    aria = "Daily percent change comparison with Shaffer (2017): " + "; ".join(
        f"{name} {signed_pct(val)}" + (f" (range {signed_pct(lo)} to {signed_pct(hi)})" if lo is not None else "")
        for name, _, val, lo, hi in rows
    )
    out = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{escape(aria)}">']
    for mark in marks:
        mx = x(mark)
        cls = "zero" if mark == 0 else "grid"
        lbl = f"+{number(mark)}%" if mark > 0 else f"{number(mark)}%"
        out.append(
            f'<line class="{cls}" x1="{mx:.1f}" x2="{mx:.1f}" y1="8" y2="{h - 32}"/>'
            f'<text x="{mx:.1f}" y="{h - 12}" text-anchor="middle">{lbl}</text>'
        )

    for i, (name, kind, val, lo, hi) in enumerate(rows):
        y = 24 + step * i
        if i in (1, 3):
            out.append(f'<line class="grid" x1="0" x2="{w}" y1="{y - step / 2:.1f}" y2="{y - step / 2:.1f}"/>')
        txt_cls = "svg-bold" if i == 0 else "svg-ink"
        out.append(f'<text class="{txt_cls}" x="{left - 12}" y="{y + 4}" text-anchor="end">{escape(name)}</text>')
        tip = f"{name}: {signed_pct(val)}"
        if lo is not None and hi is not None:
            tip += f"\nRange {signed_pct(lo)} to {signed_pct(hi)}"
            out.append(
                f'<line x1="{x(lo):.1f}" x2="{x(hi):.1f}" y1="{y}" y2="{y}" '
                f'stroke="var(--dusk)" stroke-width="3" stroke-linecap="round"/>'
            )
            for b in (lo, hi):
                out.append(
                    f'<line x1="{x(b):.1f}" x2="{x(b):.1f}" y1="{y - 5}" y2="{y + 5}" '
                    f'stroke="var(--dusk)" stroke-width="2"/>'
                )
        cx = x(val)
        if kind == "study":
            out.append(
                f'<circle cx="{cx:.1f}" cy="{y}" r="5.5" fill="var(--dusk)" stroke="var(--surface)" stroke-width="2"/>'
            )
        else:
            out.append(
                f'<polygon points="{cx:.1f},{y - 6} {cx + 6:.1f},{y} {cx:.1f},{y + 6} {cx - 6:.1f},{y}" '
                f'fill="var(--blue)" stroke="var(--surface)" stroke-width="1.5"/>'
            )
        out.append(f'<text class="{txt_cls}" x="{w - 2}" y="{y + 4}" text-anchor="end">{signed_pct(val)}</text>')
        out.append(
            f'<rect class="hit" x="{left}" y="{y - 14}" width="{plot_right - left}" height="28" '
            f'data-tip="{escape(tip)}"/>'
        )
    out.append("</svg>")
    return f'<div class="chart-box">{"".join(out)}</div>'


def checks_section(checks, synth):
    core, loo = [], []
    for row in checks.itertuples(index=False):
        name, val = str(row.check), float(row.daily_pct)
        match = LEAVE_ONE_OUT.match(name)
        if match:
            loo.append((match.group(1), val))
        else:
            core.append((name, val))

    core_rows = "".join(
        f'<tr><td>{escape(name)}</td><td class="num">{signed_pct(val)}</td></tr>'
        for name, val in core
    )
    core_html = (
        '<div class="scroll" tabindex="0" role="region" aria-label="Alternative checks">'
        '<table><thead><tr><th scope="col">Check</th><th scope="col" class="num">Daily change</th></tr></thead>'
        f'<tbody>{core_rows}</tbody></table></div>'
    ) if core else ""

    loo_html = ""
    if loo:
        items = "".join(
            f'<li><span class="loo-year">Without {yr}</span><span class="loo-val">{signed_pct(val)}</span></li>'
            for yr, val in loo
        )
        loo_html = (
            '<h3>Leaving out one year at a time</h3>'
            f'<ul class="loo-grid">{items}</ul>'
        )

    sc_rows = "".join(
        f'<tr><th scope="row">{escape(NAMES.get(str(r.region), str(r.region)))}</th>'
        f'<td class="num">{signed_pct(float(r.pct))}</td>'
        f'<td class="num">{float(r.pre_rmse_pct):.2f}%</td>'
        f'<td class="weights">{escape(str(r.weights))}</td></tr>'
        for r in synth.itertuples(index=False)
    )
    sc_html = (
        '<h3>Second method: synthetic control</h3>'
        '<p class="muted">A weighted blend of Ontario zones and Quebec matched to each province before the change. '
        'Fit before is the typical daily miss before the change date. This method is rough: in 2025, when nothing '
        f'special happened, it gave {signed_pct(ORDINARY["blend_bc"])} for BC and {signed_pct(ORDINARY["blend_ab"])} '
        'for Alberta, so it can\'t confirm or rule out a small effect.</p>'
        '<div class="scroll" tabindex="0" role="region" aria-label="Synthetic control estimates">'
        '<table><thead><tr><th scope="col">Province</th><th scope="col" class="num">Estimate</th>'
        '<th scope="col" class="num">Fit before</th><th scope="col">Donor blend</th></tr></thead>'
        f'<tbody>{sc_rows}</tbody></table></div>'
    )
    return core_html + loo_html + sc_html


def cell(value):
    if pd.isna(value):
        return ""
    return f"{value:,.2f}" if isinstance(value, float) else str(value)


def html_table(table, caption_label):
    head = "".join(f'<th scope="col">{escape(c.replace("_", " "))}</th>' for c in table.columns)
    body = "".join(
        "<tr>" + "".join(f"<td>{escape(cell(v))}</td>" for v in row) + "</tr>"
        for row in table.itertuples(index=False)
    )
    return (
        f'<div class="scroll" tabindex="0" role="region" aria-label="{escape(caption_label)}">'
        f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>"
    )


def page(tables, label):
    headline, hourly = tables["headline"], tables["hourly"]
    top = headline.iloc[0]
    is_synthetic = label == SYNTHETIC_LABEL

    banner = (
        f'<p class="banner-synthetic" role="note"><strong>{escape(label)}.</strong> '
        f"Every number on this page is made up to test the report layout.</p>"
    ) if is_synthetic else ""
    quiet_label = "" if is_synthetic else f'<p class="data-line">Data: {escape(label)}</p>'

    size = float(hourly["largest_fake_year_pct"].iloc[0])
    hourly_cards = "".join(
        hour_chart(list(hourly.loc[hourly["region"].eq(region), "pct"]), NAMES[region], size, hourly["pct"])
        for region in SHAFFER
    )

    csv_links = " ".join(f'<a href="tableau/{name}.csv">{name}.csv</a>' for name, _, _ in SOURCES)
    full_tables = "".join(
        f"<h3>{escape(name)}</h3><p class=\"muted\">{escape(text)}. From <code>{escape(model)}</code>.</p>"
        + html_table(tables[name].drop(columns="data_label"), f"{name} table")
        for name, text, model in SOURCES
    )

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light dark">
<meta name="theme-color" content="#f6f8fa" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#101720" media="(prefers-color-scheme: dark)">
<meta name="description" content="Did staying on daylight time change electricity use in BC and Alberta?">
<title>Last Clock Change</title>
<link rel="icon" href="data:,">
<style>{CSS}</style>
</head>
<body>
<a class="skip" href="#main">Skip to main content</a>
<div class="wrap">
<main id="main">
{banner}
<h1>Did staying on daylight time change electricity use in BC and Alberta?</h1>
<p>On 1 November 2026 most of BC and Alberta stayed on daylight time. Most of Ontario went back an hour, so it is the
comparison.</p>
{answer_block(headline, tables["fake_years"])}

<section aria-labelledby="sec-crowd">
<h2 id="sec-crowd">2026 among the 19 ordinary years</h2>
<p class="muted">The same model was run 19 times pretending each earlier year was the clock change. If 2026 sits inside
that crowd, ordinary years move just as much; if it sits outside, there is a shift to report.</p>
{placebo_chart(tables["fake_years"], top)}
</section>

<section aria-labelledby="sec-hourly">
<h2 id="sec-hourly">Effect by hour of the local day</h2>
<p class="muted">Percent change at each local clock hour. Inside the shaded band (&plusmn;{size:.2f}%), 2026 is no
more extreme than the largest hourly shift seen in any fake year.</p>
<div class="key">
  <span class="key-item"><span class="swatch-band"></span>Fake-year band (&plusmn;{size:.2f}%)</span>
</div>
<div class="hour-grid">{hourly_cards}</div>
</section>

<section aria-labelledby="sec-shaffer">
<h2 id="sec-shaffer">This estimate next to Shaffer (2017)</h2>
<p class="muted">Shaffer (2017) is an earlier estimate of the effect of staying on daylight time. Only the average of BC
and Alberta has a range in this chart; the province estimates and the 2017 numbers are single points.</p>
<div class="key">
  <span class="key-item"><span class="swatch" style="background:var(--dusk)"></span>This study</span>
  <span class="key-item"><span class="swatch-diamond" style="background:var(--blue)"></span>
  Shaffer (2017), earlier estimate</span>
</div>
{shaffer_chart(headline)}
</section>

<section aria-labelledby="sec-checks">
<h2 id="sec-checks">Other checks and the second method</h2>
<p class="muted">Every estimate from the analysis plan is shown, including those that point another way. In ordinary
years the first check has been as large as {ORDINARY["before"]:.2f}% and Ontario against Quebec
{ORDINARY["quebec"]:.2f}%, so sizes below that are no warning by themselves.</p>
{checks_section(tables["checks"], tables["synthetic_control"])}
</section>

<section aria-labelledby="sec-method">
<h2 id="sec-method">How it was done and its limits</h2>
<p>This study compares hourly electricity demand in the 28 days after the first Sunday in November with the 28 days
before, compares 2026 against 2007 to 2025, and compares BC and Alberta against Ontario without its Northwest zone.
The regression adjusts for heating and cooling temperatures, day of week, and statutory holidays. Uncertainty comes
from running the same model on each of the 19 earlier years as a fake change date. The analysis plan and decision rule
were committed on 26 December 2026, after the change itself but before any of that November's demand was analysed.</p>
<h3>Limits</h3>
<ul class="limits">
  <li>This is one event in two provinces, so ordinary regression standard errors would understate uncertainty.</li>
  <li>It can only find large effects. "Effect found" needed more than {ORDINARY["found"]:.2f}% in size, and earlier
  research expected 1 to 2%. The range is too wide for "No meaningful effect" to be called either. Both were written
  down before the data was opened.</li>
  <li>The answer depends on which earlier years count as normal. Every one from 2021 to 2025 came out negative. A check
  added after the result, with only recent years, gives {signed_pct(RECENT[2016])} (from 2016) to
  {signed_pct(RECENT[2022])} (from 2022). So the range is approximate.</li>
  <li>With 19 earlier years, the p value cannot go below 0.05.</li>
  <li>Ontario is not untouched: its own electricity demand reacts to its fall clock change.</li>
  <li>Only the first 28 days decide the verdict; winter weather and later months can differ.</li>
</ul>
<h3>Code, plan, and files</h3>
<ul class="links">
  <li><a href="{REPO_URL}">Code on GitHub</a></li>
  <li><a href="{PLAN_URL}">Analysis plan (ANALYSIS_PLAN.md)</a></li>
  <li><a href="last_clock_change.xlsx">Excel workbook (last_clock_change.xlsx)</a></li>
</ul>
{quiet_label}
<div class="csv-list"><span>CSV tables in <code>tableau/</code>:</span> {csv_links}</div>
<p class="credits">Built by Claude Code agents, directed by the owner. Data credits: BC Hydro, AESO, IESO,
Hydro-Quebec, Statistics Canada, Environment and Climate Change Canada.</p>
</section>

<section aria-labelledby="sec-tables">
<h2 id="sec-tables">Full tables</h2>
<details><summary>Show all six tables</summary>{full_tables}</details>
</section>
</main>
</div>
<div id="tip" role="status" aria-live="polite"></div>
<script>{SCRIPT}</script>
</body>
</html>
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
