"""Turn the saved result tables into a web page, an Excel workbook and CSV files for Tableau.

    uv run --group analysis python -m dashboard.build --results data/results --out data/dashboard
    uv run --group analysis python -m dashboard.build --results data/results_synthetic --out data/dashboard_synthetic

It computes nothing beyond counting how many fake years are at least as large as 2026: every other number is read
from the tables analysis/run.py saved, whose label goes on every output.
"""
import argparse
import json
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
DONOR_ITEM = re.compile(r"^([A-Z0-9_]+)\s+([0-9.]+)$")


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
:root{
  color-scheme:light dark;
  --bg:#F8FAFC;
  --surface:#FFFFFF;
  --band:#EEF2F7;
  --ink:#0F172A;
  --muted:#475569;
  --rule:#CBD5E1;
  --rule-soft:#E2E8F0;
  --blue:#1E40AF;
  --blue-soft:#DBEAFE;
  --dusk:#EA580C;
  --dusk-ink:#C2410C;
  --dusk-tint:#FFF7ED;
  --donor-1:#1E40AF;
  --donor-2:#3B82F6;
  --donor-3:#64748B;
  --donor-4:#94A3B8;
  --notice-bg:#FEF3C7;
  --notice-border:#B45309;
  --notice-ink:#78350F;
  --font-serif:"Source Serif 4",Georgia,"Times New Roman",serif;
  --font-sans:"IBM Plex Sans",-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;
  --font-mono:"IBM Plex Mono",ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
  --ease-out:cubic-bezier(0.23,1,0.32,1);
  --ease-in-out:cubic-bezier(0.77,0,0.175,1);
}
@media(prefers-color-scheme:dark){
  :root:not([data-theme="light"]){
    --bg:#0B1120;
    --surface:#111827;
    --band:#1E293B;
    --ink:#F1F5F9;
    --muted:#94A3B8;
    --rule:#334155;
    --rule-soft:#1E293B;
    --blue:#60A5FA;
    --blue-soft:#1E3A5F;
    --dusk:#FB923C;
    --dusk-ink:#FB923C;
    --dusk-tint:#27170E;
    --donor-1:#60A5FA;
    --donor-2:#3B82F6;
    --donor-3:#94A3B8;
    --donor-4:#64748B;
    --notice-bg:#2E2009;
    --notice-border:#F59E0B;
    --notice-ink:#FEF3C7;
  }
}
:root[data-theme="dark"]{
  color-scheme:dark;
  --bg:#0B1120;
  --surface:#111827;
  --band:#1E293B;
  --ink:#F1F5F9;
  --muted:#94A3B8;
  --rule:#334155;
  --rule-soft:#1E293B;
  --blue:#60A5FA;
  --blue-soft:#1E3A5F;
  --dusk:#FB923C;
  --dusk-ink:#FB923C;
  --dusk-tint:#27170E;
  --donor-1:#60A5FA;
  --donor-2:#3B82F6;
  --donor-3:#94A3B8;
  --donor-4:#64748B;
  --notice-bg:#2E2009;
  --notice-border:#F59E0B;
  --notice-ink:#FEF3C7;
}
:root[data-theme="light"]{color-scheme:light}
*{box-sizing:border-box}
html{background:var(--bg);color:var(--ink);-webkit-text-size-adjust:100%;scroll-behavior:smooth}
@media(prefers-reduced-motion:reduce){html{scroll-behavior:auto}}
body{margin:0;font:400 16px/1.64 var(--font-sans);color:var(--ink);background:var(--bg);
  -webkit-font-smoothing:antialiased;text-rendering:optimizeLegibility}
.skip{position:absolute;left:-9999px;top:0;background:var(--ink);color:var(--bg);padding:8px 14px;
  font-weight:600;text-decoration:none;z-index:40;border-radius:3px}
.skip:focus-visible{left:12px;top:12px}
.wrap{max-width:920px;margin:0 auto;padding:24px 22px 80px}
a{color:var(--blue);text-underline-offset:3px;text-decoration-thickness:1px;
  transition:color 140ms ease}
@media(hover:hover) and (pointer:fine){a:hover{color:var(--ink)}}
a:focus-visible,button:focus-visible,summary:focus-visible,input:focus-visible,.scroll:focus-visible,
  [tabindex="0"]:focus-visible{outline:2px solid var(--blue);outline-offset:2px}
button{font-family:inherit;cursor:pointer;touch-action:manipulation}
button:active{transform:scale(0.97)}
@media(prefers-reduced-motion:reduce){button:active{transform:none}}

/* Masthead */
.masthead{display:flex;justify-content:space-between;align-items:center;gap:12px;flex-wrap:wrap;
  padding-bottom:14px;margin-bottom:26px;border-bottom:1px solid var(--rule)}
.masthead-note{font-size:13.5px;color:var(--muted);margin:0}
.masthead-note strong{color:var(--ink);font-weight:600}
.theme-btn{display:inline-flex;align-items:center;gap:7px;padding:6px 11px;border-radius:4px;
  border:1px solid var(--rule);background:var(--surface);color:var(--ink);font-size:13px;font-weight:500;
  transition:background-color 150ms ease,border-color 150ms ease,transform 140ms var(--ease-out)}
@media(hover:hover) and (pointer:fine){.theme-btn:hover{border-color:var(--blue);color:var(--blue)}}
.theme-btn svg{width:14px;height:14px;flex:none;display:block}

/* Synthetic banner */
.banner-synthetic{background:var(--notice-bg);color:var(--notice-ink);border:1px solid var(--notice-border);
  border-left:4px solid var(--notice-border);border-radius:4px;padding:11px 15px;margin:0 0 24px;font-size:14.5px}
.banner-synthetic strong{font-weight:700}

/* Editorial typography */
h1{font-family:var(--font-serif);font-weight:600;font-size:clamp(1.95rem,4vw,2.75rem);line-height:1.14;
  letter-spacing:-0.02em;margin:0 0 14px;max-width:24ch;text-wrap:balance;color:var(--ink)}
.lead{font-size:1.05rem;line-height:1.62;color:var(--muted);max-width:64ch;margin:0 0 22px}
section{margin-top:48px;padding-top:26px;border-top:1px solid var(--rule-soft)}
h2{font-family:var(--font-serif);font-weight:600;font-size:clamp(1.35rem,2.3vw,1.62rem);line-height:1.22;
  letter-spacing:-0.015em;margin:0 0 10px;text-wrap:balance;scroll-margin-top:24px;color:var(--ink)}
h3{font-family:var(--font-sans);font-weight:600;font-size:1rem;line-height:1.35;margin:26px 0 8px;color:var(--ink)}
p{margin:0 0 12px;max-width:68ch}
.muted,.key,figcaption{color:var(--muted);font-size:14px}
.mono{font-family:var(--font-mono);font-variant-numeric:tabular-nums}

/* Hero verdict panel & identification spec bar */
.answer{background:var(--surface);border:1px solid var(--rule);border-left:4px solid var(--muted);
  border-radius:4px;padding:18px 20px 16px;margin:0 0 14px}
.answer.is-found{border-left-color:var(--dusk)}
.answer.is-none{border-left-color:var(--blue)}
.answer.is-unclear{border-left-color:var(--dusk)}
.answer-prose{font-size:clamp(1.02rem,1.5vw,1.12rem);line-height:1.58;margin:0 0 16px;max-width:68ch;color:var(--ink)}
.answer-prose strong{font-weight:700;color:var(--ink)}
.kpi-strip{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px 16px;
  padding:14px 0;margin:0 0 12px;border-top:1px solid var(--rule-soft);border-bottom:1px solid var(--rule-soft)}
.kpi{min-width:0}
.kpi-label{display:block;font-size:12.5px;color:var(--muted);margin-bottom:3px}
.kpi-value{display:block;font-family:var(--font-mono);font-size:clamp(1.08rem,1.8vw,1.32rem);
  font-weight:600;color:var(--ink);font-variant-numeric:tabular-nums;line-height:1.25}
.kpi-value.is-2026{color:var(--dusk-ink)}
.kpi-sub{display:block;font-size:12px;color:var(--muted);margin-top:2px}
.answer .provinces{font-size:13.5px;color:var(--muted);margin:0;font-family:var(--font-mono);
  font-variant-numeric:tabular-nums}

.spec-bar{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));border:1px solid var(--rule);
  border-radius:4px;background:var(--surface);margin:0 0 12px;overflow:hidden}
.spec-cell{padding:10px 12px;border-right:1px solid var(--rule-soft);min-width:0}
.spec-cell:last-child{border-right:none}
.spec-k{display:block;font-size:11.5px;color:var(--muted);margin-bottom:2px}
.spec-v{display:block;font-size:13px;font-weight:500;color:var(--ink);line-height:1.35;overflow-wrap:anywhere}

/* Figure frames & keys */
figure{margin:0}
.chart-box{background:var(--surface);border:1px solid var(--rule);border-radius:4px;padding:16px 16px 12px}
figcaption{margin:10px 0 0;line-height:1.54;max-width:74ch}
.key{display:flex;flex-wrap:wrap;gap:8px 20px;align-items:center;margin:0 0 12px}
.key-item{display:inline-flex;align-items:center;gap:7px;font-size:13.5px}
.swatch{display:inline-block;width:11px;height:11px;border-radius:50%;flex:none}
.swatch-band{display:inline-block;width:18px;height:10px;border-radius:2px;background:var(--band);
  border:1px solid var(--rule);flex:none}
.swatch-diamond{display:inline-block;width:10px;height:10px;transform:rotate(45deg);flex:none}

/* Interactive controls & live readout bars */
.ctrl-row{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px 14px;
  padding-bottom:12px;margin-bottom:12px;border-bottom:1px solid var(--rule-soft)}
.seg{display:inline-flex;background:var(--band);border:1px solid var(--rule);border-radius:4px;padding:2px;gap:2px}
.seg-btn{border:0;background:transparent;color:var(--muted);font-size:13px;font-weight:500;padding:5px 10px;
  border-radius:3px;transition:background-color 150ms ease,color 150ms ease,transform 140ms var(--ease-out)}
.seg-btn[aria-pressed="true"]{background:var(--surface);color:var(--ink);font-weight:600;
  box-shadow:0 1px 2px rgba(15,23,42,0.08)}
@media(hover:hover) and (pointer:fine){.seg-btn:not([aria-pressed="true"]):hover{color:var(--ink)}}

.readout-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:8px 14px;
  padding:10px 12px;background:var(--bg);border:1px solid var(--rule-soft);border-radius:4px;margin-bottom:12px}
.readout-cell{min-width:0}
.readout-k{display:block;font-size:11.5px;color:var(--muted)}
.readout-v{display:block;font-family:var(--font-mono);font-size:14px;font-weight:600;color:var(--ink);
  font-variant-numeric:tabular-nums;overflow-wrap:anywhere}
.readout-v.is-2026{color:var(--dusk-ink)}
.readout-v.is-blue{color:var(--blue)}

/* Placebo 20-year permutation strip */
.perm-wrap{margin-top:12px;padding-top:12px;border-top:1px solid var(--rule-soft)}
.perm-head{display:flex;justify-content:space-between;align-items:baseline;gap:8px;flex-wrap:wrap;
  margin-bottom:8px;font-size:12.5px;color:var(--muted)}
.perm-bars{display:grid;grid-template-columns:repeat(20,minmax(0,1fr));gap:4px;align-items:end}
.perm-btn{position:relative;display:flex;flex-direction:column;align-items:center;gap:4px;
  padding:6px 1px 4px;border:1px solid transparent;border-radius:3px;background:transparent;color:var(--muted);
  transition:background-color 140ms ease,border-color 140ms ease,transform 140ms var(--ease-out)}
@media(hover:hover) and (pointer:fine){.perm-btn:hover{background:var(--band);border-color:var(--rule)}}
.perm-btn.is-active{background:var(--blue-soft);border-color:var(--blue);color:var(--ink)}
.perm-btn.is-2026.is-active{background:var(--dusk-tint);border-color:var(--dusk);color:var(--dusk-ink)}
.perm-track{position:relative;width:100%;height:54px}
.perm-zero{position:absolute;left:0;right:0;height:1px;background:var(--rule)}
.perm-fill{position:absolute;left:22%;right:22%;border-radius:2px;background:var(--blue);opacity:0.82;
  transition:opacity 140ms ease}
.perm-btn.is-2026 .perm-fill{background:var(--dusk);opacity:1}
.perm-btn.is-active .perm-fill{opacity:1}
.perm-yr{font-family:var(--font-mono);font-size:10.5px;line-height:1;font-variant-numeric:tabular-nums}
.perm-btn.is-2026 .perm-yr{color:var(--dusk-ink);font-weight:700}

/* Synchronized 24-hour scrubber */
.scrubber-panel{background:var(--surface);border:1px solid var(--rule);border-radius:4px;padding:14px 16px;
  margin-bottom:14px}
.scrubber-top{display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:10px 16px;
  margin-bottom:12px}
.scrubber-ctl{display:flex;flex-wrap:wrap;align-items:center;gap:8px 12px;flex:1 1 280px;min-width:0}
.scrubber-ctl label{font-size:13.5px;font-weight:600;color:var(--ink);white-space:nowrap}
.scrubber-range{flex:1 1 180px;min-width:140px;accent-color:var(--dusk);height:6px;cursor:pointer}
.jump-group{display:flex;flex-wrap:wrap;gap:6px}
.jump-btn{border:1px solid var(--rule);background:var(--bg);color:var(--ink);font-size:12.5px;font-weight:500;
  padding:5px 10px;border-radius:4px;font-family:var(--font-mono);font-variant-numeric:tabular-nums;
  transition:border-color 140ms ease,background-color 140ms ease,color 140ms ease,transform 140ms var(--ease-out)}
@media(hover:hover) and (pointer:fine){.jump-btn:hover{border-color:var(--dusk);color:var(--dusk-ink)}}
.jump-btn.is-active{background:var(--dusk-tint);border-color:var(--dusk);color:var(--dusk-ink);font-weight:600}

.hour-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:16px}
.hour-card-head{display:flex;justify-content:space-between;align-items:baseline;gap:8px;margin:0 0 8px}
.hour-card-head h3{margin:0;font-size:1rem}
.hour-card-stat{font-family:var(--font-mono);font-size:13px;font-weight:600;color:var(--dusk-ink);
  font-variant-numeric:tabular-nums}

/* SVG styling */
svg{width:100%;height:auto;display:block;overflow:hidden}
svg text{fill:var(--muted);font-family:var(--font-mono);font-size:11.5px;font-variant-numeric:tabular-nums}
.hour-grid svg text{font-size:12.5px}
.svg-sans{font-family:var(--font-sans)}
.svg-ink{fill:var(--ink)}
.svg-dusk{fill:var(--dusk-ink);font-weight:700;font-size:13px}
.svg-bold{fill:var(--ink);font-weight:600}
.svg-halo{paint-order:stroke;stroke:var(--surface);stroke-width:4px;stroke-linejoin:round}
.grid{stroke:var(--rule-soft);stroke-width:1}
.axis-line{stroke:var(--rule);stroke-width:1}
.zero{stroke:var(--muted);stroke-width:1.3}
.line{fill:none;stroke-width:2.25;stroke-linejoin:round;stroke-linecap:round}
.sync-cursor{stroke:var(--dusk);stroke-width:1.5;stroke-dasharray:3 2;pointer-events:none}
.sync-dot{fill:var(--dusk);stroke:var(--surface);stroke-width:2;pointer-events:none}
.placebo-dot{cursor:pointer;transition:opacity 140ms ease}
.hit{fill:transparent;cursor:pointer;touch-action:manipulation}
@media(hover:hover) and (pointer:fine){.hit:hover{fill:var(--blue);fill-opacity:0.08}}

/* Tables */
.scroll{overflow-x:auto;max-width:100%;border:1px solid var(--rule);border-radius:4px;background:var(--surface)}
table{border-collapse:collapse;width:100%;font-size:14px;margin:0}
th,td{padding:9px 14px;text-align:left;border-bottom:1px solid var(--rule-soft);vertical-align:top;
  font-variant-numeric:tabular-nums}
tbody tr:last-child td,tbody tr:last-child th{border-bottom:none}
thead th{font-weight:600;color:var(--ink);background:var(--bg);border-bottom:1px solid var(--rule);font-size:13px}
td.num,th.num{text-align:right;white-space:nowrap;font-family:var(--font-mono);font-size:13.5px}
td.weights{min-width:220px}

/* Leave-one-out sensitivity strip */
.loo-wrap{background:var(--surface);border:1px solid var(--rule);border-radius:4px;padding:14px 16px 12px;
  margin:10px 0 20px}
.loo-head{display:flex;justify-content:space-between;align-items:baseline;flex-wrap:wrap;gap:8px;
  margin-bottom:8px;font-size:13px;color:var(--muted)}
.loo-head strong{font-family:var(--font-mono);color:var(--ink);font-weight:600}
.loo-grid{list-style:none;padding:10px 0 0;margin:10px 0 0;border-top:1px solid var(--rule-soft);
  display:grid;grid-template-columns:repeat(auto-fill,minmax(132px,1fr));gap:4px 12px}
.loo-grid li{padding:0;border-radius:3px}
.loo-btn{appearance:none;border:0;background:transparent;width:100%;display:flex;justify-content:space-between;
  gap:8px;padding:4px 6px;border-radius:3px;font-size:12.5px;font-family:var(--font-mono);
  font-variant-numeric:tabular-nums;white-space:nowrap;cursor:pointer;text-align:left;
  transition:background-color 140ms ease}
.loo-grid li.is-active .loo-btn{background:var(--blue-soft)}
.loo-grid li.is-active .loo-year{color:var(--ink)}
.loo-year{color:var(--muted)}.loo-val{font-weight:600;color:var(--ink)}

/* Donor weight bars */
.donor-bar{display:flex;height:10px;border-radius:2px;overflow:hidden;background:var(--band);
  border:1px solid var(--rule-soft);margin-bottom:6px;max-width:340px}
.donor-seg{height:100%;min-width:3px}
.donor-seg-0{background:var(--donor-1)}
.donor-seg-1{background:var(--donor-2)}
.donor-seg-2{background:var(--donor-3)}
.donor-seg-3{background:var(--donor-4)}
.donor-legend{display:flex;flex-wrap:wrap;gap:4px 12px;font-family:var(--font-mono);font-size:12px;
  color:var(--muted);line-height:1.45}
.donor-item{display:inline-flex;align-items:center;gap:5px;white-space:nowrap}
.donor-dot{display:inline-block;width:8px;height:8px;border-radius:2px;flex:none}
.donor-raw{font-family:var(--font-mono);font-size:12.5px;color:var(--muted);overflow-wrap:anywhere}

/* Method, limits, links, disclosures */
.limits{padding-left:20px;margin:8px 0 18px;max-width:68ch}
.limits li{margin:0 0 8px}
.links{display:flex;flex-wrap:wrap;gap:8px 18px;padding:0;margin:10px 0 16px;list-style:none;font-size:14.5px;
  font-weight:500}
.data-line{font-family:var(--font-mono);font-size:12.5px;color:var(--muted);margin:0 0 14px;
  overflow-wrap:anywhere;background:var(--surface);border:1px solid var(--rule-soft);border-radius:4px;
  padding:8px 12px}
.csv-list{display:flex;flex-wrap:wrap;gap:4px 12px;align-items:baseline;font-size:13.5px;color:var(--muted);
  margin:0 0 16px;line-height:1.7}
.csv-list a{white-space:nowrap;font-family:var(--font-mono);font-size:13px}
.credits{font-size:13.5px;color:var(--muted);margin:16px 0 0;padding-top:14px;border-top:1px solid var(--rule)}
details{margin-top:8px;border:1px solid var(--rule);border-radius:4px;background:var(--surface);padding:10px 14px}
summary{cursor:pointer;font-weight:600;color:var(--blue);display:inline-block;padding:4px 2px;
  touch-action:manipulation;font-size:14.5px}
@media(hover:hover) and (pointer:fine){summary:hover{color:var(--ink)}}
details[open] summary{margin-bottom:8px}
code{font-family:var(--font-mono);font-size:0.88em;background:var(--band);padding:1px 4px;border-radius:3px}
#tip{position:fixed;display:none;background:var(--ink);color:var(--bg);padding:7px 10px;font-size:12.5px;
  font-family:var(--font-mono);pointer-events:none;white-space:pre;border-radius:4px;z-index:50;
  font-variant-numeric:tabular-nums;box-shadow:0 4px 12px rgba(15,23,42,0.22)}

/* Responsive breakpoints */
@media(max-width:780px){
  .kpi-strip{grid-template-columns:repeat(2,minmax(0,1fr))}
  .spec-bar{grid-template-columns:repeat(2,minmax(0,1fr))}
  .spec-cell{border-bottom:1px solid var(--rule-soft)}
  .hour-grid{grid-template-columns:1fr}
  .readout-grid{grid-template-columns:repeat(2,minmax(0,1fr))}
}
@media(max-width:640px){
  .perm-bars{grid-template-columns:repeat(10,minmax(0,1fr));gap:4px 3px}
  .perm-track{height:42px}
  svg text{font-size:13px}
  .hour-grid svg text{font-size:14px}
  .svg-dusk{font-size:14.5px}
}
@media(max-width:440px){
  .wrap{padding:16px 14px 56px}
  .answer{padding:14px 14px 12px}
  .chart-box,.scrubber-panel,.loo-wrap{padding:12px 10px 10px}
  th,td{padding:8px 10px}
  .spec-bar{grid-template-columns:1fr}
  .spec-cell{border-right:none}
}
"""

THEME_INIT = """
(()=>{
  try{
    const saved=localStorage.getItem('lcc-theme');
    if(saved==='light'||saved==='dark'){document.documentElement.dataset.theme=saved;}
  }catch(_){}
})();
"""

SCRIPT = """
(()=>{
const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches;
const fmt=v=>(v>=0?'+':'')+v.toFixed(2)+'%';

// 1. Theme toggle
const themeBtn=document.getElementById('theme-toggle');
const themeMeta=document.querySelector('meta[name="theme-color"]:not([media])');
const syncThemeUI=()=>{
  if(!themeBtn)return;
  const root=document.documentElement;
  const explicit=root.dataset.theme;
  const dark=explicit?explicit==='dark':matchMedia('(prefers-color-scheme: dark)').matches;
  themeBtn.setAttribute('aria-pressed',String(dark));
  themeBtn.setAttribute('aria-label',dark?'Switch to light theme':'Switch to dark theme');
  const lbl=themeBtn.querySelector('.theme-lbl');
  if(lbl)lbl.textContent=dark?'Light theme':'Dark theme';
  if(themeMeta)themeMeta.content=dark?'#0B1120':'#F8FAFC';
};
if(themeBtn){
  syncThemeUI();
  themeBtn.addEventListener('click',()=>{
    const root=document.documentElement;
    const explicit=root.dataset.theme;
    const isDark=explicit?explicit==='dark':matchMedia('(prefers-color-scheme: dark)').matches;
    const next=isDark?'light':'dark';
    root.dataset.theme=next;
    try{localStorage.setItem('lcc-theme',next);}catch(_){}
    syncThemeUI();
  });
}

// 2. Single orchestrated 2026 mark settle
const mark=document.getElementById('mark-2026');
if(mark&&!reduced&&typeof mark.animate==='function'){
  const dx=Number(mark.dataset.dx||0);
  mark.animate(
    [{transform:`translate(${dx}px,-8px)`,opacity:0.4},{transform:'translate(0px,0px)',opacity:1}],
    {duration:360,easing:'cubic-bezier(0.23,1,0.32,1)',fill:'backwards'}
  );
}

// 3. Interactive Placebo Permutation Explorer
const pDataEl=document.getElementById('placebo-data');
if(pDataEl){
  const pData=JSON.parse(pDataEl.textContent);
  const items=pData.items;
  const realPct=pData.real_pct;
  const nFake=pData.n_fake;
  const byYr=new Map(items.map(d=>[d.year,d]));
  const ring=document.getElementById('placebo-ring');
  const barsEl=document.getElementById('placebo-bars');
  const sortBtns=document.querySelectorAll('[data-placebo-sort]');
  const elYr=document.getElementById('p-read-yr');
  const elEst=document.getElementById('p-read-est');
  const elRank=document.getElementById('p-read-rank');
  const elCmp=document.getElementById('p-read-cmp');
  const orderNote=document.getElementById('perm-order-note');
  let mode='effect';
  let activeYear=2026;

  const selectYear=yr=>{
    const d=byYr.get(yr);
    if(!d)return;
    activeYear=yr;
    if(ring){
      ring.setAttribute('cx',d.cx.toFixed(1));
      ring.setAttribute('cy',d.cy.toFixed(1));
      ring.setAttribute('r',d.is_real?'11.5':'9.5');
      ring.setAttribute('stroke',d.is_real?'var(--dusk)':'var(--blue)');
      ring.style.opacity='1';
    }
    if(elYr){
      elYr.textContent=d.is_real?'2026 (Treatment)':d.year+' (Placebo)';
      elYr.className='readout-v '+(d.is_real?'is-2026':'is-blue');
    }
    if(elEst){
      elEst.textContent=fmt(d.val);
      elEst.className='readout-v '+(d.is_real?'is-2026':'');
    }
    if(elRank)elRank.textContent='#'+d.mag_rank+' of '+items.length+' by |shift|';
    if(elCmp){
      if(d.is_real){
        elCmp.textContent=pData.as_large+' of '+nFake+' ordinary years >= |2026|';
      }else{
        const cmp=Math.abs(d.val)>=Math.abs(realPct)?'At least as large as 2026':'Smaller than 2026';
        elCmp.textContent=cmp;
      }
    }
    if(barsEl){
      for(const btn of barsEl.children){
        const active=Number(btn.dataset.year)===yr;
        btn.classList.toggle('is-active',active);
        btn.setAttribute('aria-pressed',String(active));
      }
    }
  };

  const renderBars=()=>{
    if(!barsEl)return;
    const sorted=[...items].sort((a,b)=>mode==='effect'?(a.val-b.val||a.year-b.year):(a.year-b.year));
    const maxAbs=Math.max(...items.map(d=>Math.abs(d.val)),0.5);
    const frag=document.createDocumentFragment();
    for(const d of sorted){
      const btn=document.createElement('button');
      btn.type='button';
      btn.className='perm-btn'+(d.is_real?' is-2026':'')+(d.year===activeYear?' is-active':'');
      btn.dataset.year=String(d.year);
      btn.setAttribute('aria-pressed',String(d.year===activeYear));
      btn.setAttribute('aria-label',`${d.year} (${d.is_real?'treatment':'ordinary year'}): ${fmt(d.val)}, rank ${d.mag_rank} of ${items.length} by magnitude`);
      const hPct=Math.max(4,(Math.abs(d.val)/maxAbs)*46);
      const topPct=d.val>=0?(50-hPct):50;
      btn.innerHTML=`<span class="perm-track"><span class="perm-zero" style="top:50%"></span><span class="perm-fill" style="top:${topPct.toFixed(1)}%;height:${hPct.toFixed(1)}%"></span></span><span class="perm-yr">${d.is_real?'26':String(d.year).slice(-2)}</span>`;
      btn.addEventListener('click',()=>selectYear(d.year));
      btn.addEventListener('pointerenter',()=>{if(matchMedia('(hover:hover) and (pointer:fine)').matches)selectYear(d.year);});
      frag.appendChild(btn);
    }
    barsEl.replaceChildren(frag);
    if(orderNote){
      orderNote.textContent=mode==='effect'
        ?'Ordered by signed daily shift (most negative to most positive). Click any year.'
        :'Ordered chronologically (2007 to 2026), showing the 2021 to 2025 negative drift.';
    }
  };

  for(const btn of sortBtns){
    btn.addEventListener('click',()=>{
      mode=btn.dataset.placeboSort;
      for(const b of sortBtns)b.setAttribute('aria-pressed',String(b===btn));
      renderBars();
    });
  }

  for(const dot of document.querySelectorAll('.placebo-dot')){
    const yr=Number(dot.dataset.year);
    dot.addEventListener('click',()=>selectYear(yr));
    dot.addEventListener('focus',()=>selectYear(yr));
    dot.addEventListener('pointerenter',()=>{if(matchMedia('(hover:hover) and (pointer:fine)').matches)selectYear(yr);});
    dot.addEventListener('keydown',e=>{
      if(e.key==='Enter'||e.key===' '){e.preventDefault();selectYear(yr);}
    });
  }
  renderBars();
  selectYear(2026);
}

// 4. Synchronized 24-Hour Load-Shift Scrubber (BC vs. Alberta)
const hDataEl=document.getElementById('hourly-data');
if(hDataEl){
  const hData=JSON.parse(hDataEl.textContent);
  const slider=document.getElementById('hour-scrubber');
  const elHr=document.getElementById('h-read-hr');
  const elBc=document.getElementById('h-read-bc');
  const elAb=document.getElementById('h-read-ab');
  const elEnv=document.getElementById('h-read-env');
  const jumpBtns=document.querySelectorAll('[data-jump-hour]');

  const setHour=hr=>{
    hr=Math.max(0,Math.min(23,Number(hr)));
    if(slider&&Number(slider.value)!==hr)slider.value=String(hr);
    const bcVal=hData.BC.values[hr];
    const abVal=hData.AB.values[hr];
    const maxAbs=Math.max(Math.abs(bcVal),Math.abs(abVal));
    const margin=hData.limit-maxAbs;
    if(elHr)elHr.textContent=hr+':00 local';
    if(elBc)elBc.textContent=fmt(bcVal);
    if(elAb)elAb.textContent=fmt(abVal);
    if(elEnv){
      elEnv.textContent=margin>=0
        ?`${margin.toFixed(2)} pp inside ±${hData.limit.toFixed(2)}%`
        :`${Math.abs(margin).toFixed(2)} pp outside ±${hData.limit.toFixed(2)}%`;
    }
    for(const code of ['BC','AB']){
      const cfg=hData[code];
      const cx=cfg.xs[hr].toFixed(1);
      const cy=cfg.ys[hr].toFixed(1);
      const line=document.getElementById('sync-line-'+code);
      const dot=document.getElementById('sync-dot-'+code);
      const badge=document.getElementById('hour-stat-'+code);
      if(line){line.setAttribute('x1',cx);line.setAttribute('x2',cx);}
      if(dot){dot.setAttribute('cx',cx);dot.setAttribute('cy',cy);}
      if(badge)badge.textContent=`${hr}:00 ${fmt(cfg.values[hr])}`;
    }
    for(const btn of jumpBtns){
      const active=Number(btn.dataset.jumpHour)===hr;
      btn.classList.toggle('is-active',active);
      btn.setAttribute('aria-pressed',String(active));
    }
  };

  if(slider)slider.addEventListener('input',e=>setHour(e.target.value));
  for(const btn of jumpBtns){
    btn.addEventListener('click',()=>setHour(btn.dataset.jumpHour));
  }
  for(const hit of document.querySelectorAll('[data-sync-hour]')){
    const hr=Number(hit.dataset.syncHour);
    hit.addEventListener('click',()=>setHour(hr));
    hit.addEventListener('pointerenter',()=>{if(matchMedia('(hover:hover) and (pointer:fine)').matches)setHour(hr);});
  }
  setHour(hData.default_hour);
}

// 5. Leave-One-Out interactive highlight
const looItems=document.querySelectorAll('[data-loo-year]');
if(looItems.length){
  const looRead=document.getElementById('loo-readout');
  const setLoo=yr=>{
    for(const el of looItems){
      const match=el.dataset.looYear===yr;
      if(el.tagName==='BUTTON'&&el.parentElement)el.parentElement.classList.toggle('is-active',match);
      if(el.tagName==='BUTTON')el.setAttribute('aria-pressed',String(match));
      if(el.tagName==='circle'){
        el.setAttribute('r',match?'5.5':'3.8');
        el.setAttribute('fill',match?'var(--dusk)':'var(--blue)');
      }
      if(match&&el.dataset.looVal&&looRead){
        looRead.textContent=`Without ${yr}: ${el.dataset.looVal}`;
      }
    }
  };
  for(const el of looItems){
    const yr=el.dataset.looYear;
    el.addEventListener('pointerenter',()=>{if(matchMedia('(hover:hover) and (pointer:fine)').matches)setLoo(yr);});
    el.addEventListener('click',()=>setLoo(yr));
    el.addEventListener('focus',()=>setLoo(yr));
    if(el.tagName==='circle'){
      el.addEventListener('keydown',e=>{
        if(e.key==='Enter'||e.key===' '){e.preventDefault();setLoo(yr);}
      });
    }
  }
}

// 6. Floating hover tooltip for data-tip targets
const tip=document.getElementById('tip');
if(!tip)return;
const hide=()=>{tip.style.display='none'};
document.addEventListener('pointermove',e=>{
  const target=e.target&&e.target.closest?e.target.closest('[data-tip]'):null;
  const t=target&&target.dataset&&target.dataset.tip;
  if(!t){hide();return;}
  tip.textContent=t;
  tip.style.display='block';
  const left=Math.max(8,Math.min(e.clientX+14,innerWidth-tip.offsetWidth-8));
  const top=Math.max(8,Math.min(e.clientY+14,innerHeight-tip.offsetHeight-8));
  tip.style.left=left+'px';
  tip.style.top=top+'px';
});
document.addEventListener('pointerdown',e=>{
  const target=e.target&&e.target.closest?e.target.closest('[data-tip]'):null;
  if(!target)hide();
});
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


def _safe_json(payload):
    return json.dumps(payload, separators=(",", ":")).replace("</", "<\\/")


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
    kpis = (
        '<div class="kpi-strip">'
        f'<div class="kpi"><span class="kpi-label">Daily use (Nov 2026)</span>'
        f'<span class="kpi-value is-2026">{signed_pct(pct)}</span>'
        '<span class="kpi-sub">BC + Alberta average</span></div>'
        f'<div class="kpi"><span class="kpi-label">90% placebo range</span>'
        f'<span class="kpi-value">{signed_pct(low)} to {signed_pct(high)}</span>'
        '<span class="kpi-sub">90th-percentile placebo interval</span></div>'
        f'<div class="kpi"><span class="kpi-label">Randomization p-value</span>'
        f'<span class="kpi-value">p = {p:.2f}</span>'
        '<span class="kpi-sub">Two-sided exact test</span></div>'
        f'<div class="kpi"><span class="kpi-label">Placebo extremity</span>'
        f'<span class="kpi-value">{as_large} of {n_fake}</span>'
        '<span class="kpi-sub">Ordinary years at least as far</span></div>'
        '</div>'
    )
    return f'<div class="answer {cls}"><p class="answer-prose">{body}</p>{kpis}{prov_html}</div>'


def spec_bar(fake_years):
    n_fake = len(fake_years)
    yr_first, yr_last = int(fake_years["year"].min()), int(fake_years["year"].max())
    cells = [
        ("Estimator", "Triple difference (DDD) + Weather/Holiday"),
        ("Window", "28d pre vs 28d post"),
        ("Comparison", "BC + AB vs ON (ex-NW)"),
        ("Placebo pool", f"{n_fake} Placebo Years ({yr_first}\u2013{yr_last})"),
        ("Protocol", "Plan locked Dec 26, 2026 (pre-analysis)"),
    ]
    inner = "".join(
        f'<div class="spec-cell"><span class="spec-k">{escape(k)}</span><span class="spec-v">{escape(v)}</span></div>'
        for k, v in cells
    )
    return f'<div class="spec-bar" role="region" aria-label="Identification design summary">{inner}</div>'


def placebo_chart(fake_years, top):
    """2026 placed among the 19 ordinary years on one horizontal percent axis, with interactive explorer."""
    real_pct, low, high = float(top["daily_pct"]), float(top["low"]), float(top["high"])
    fakes = [(int(r.year), float(r.daily_pct)) for r in fake_years.itertuples()]
    fake_vals = [v for _, v in fakes]
    all_vals = fake_vals + [real_pct, low, high, 0.0]
    marks = ticks(min(all_vals), max(all_vals), count=6)

    w, h, left, right = 540, 240, 30, 30
    axis_y, crowd_y, real_y = 186, 138, 66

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
    if rx < left + 105:
        label_anchor, label_x = "start", max(left, rx - 6)
    elif rx > w - right - 105:
        label_anchor, label_x = "end", min(w - right, rx + 6)
    else:
        label_anchor, label_x = "middle", rx

    # Empirical rank by |effect| among all 20 years (1 = largest magnitude).
    all_points = [(yr, val, px, py, False) for yr, val, px, py in placed] + [(2026, real_pct, rx, real_y, True)]
    sorted_mag = sorted(all_points, key=lambda item: (-abs(item[1]), item[0]))
    mag_ranks = {item[0]: i + 1 for i, item in enumerate(sorted_mag)}
    payload = {
        "real_pct": round(real_pct, 4),
        "n_fake": n_fake,
        "as_large": as_large,
        "items": [
            {
                "year": yr,
                "val": round(val, 4),
                "cx": round(px, 2),
                "cy": round(py, 2),
                "is_real": is_real,
                "mag_rank": mag_ranks[yr],
            }
            for yr, val, px, py, is_real in all_points
        ],
    }

    aria = (
        f"2026 estimate ({signed_pct(real_pct)}, range {signed_pct(low)} to {signed_pct(high)}) compared with "
        f"{n_fake} ordinary years from {yr_first} to {yr_last}, which span {signed_pct(min_v)} in {min_yr} to "
        f"{signed_pct(max_v)} in {max_yr}."
    )
    out = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{escape(aria)}">']

    for mark in marks:
        mx = x(mark)
        cls = "zero" if mark == 0 else "grid"
        out.append(f'<line class="{cls}" x1="{mx:.1f}" x2="{mx:.1f}" y1="54" y2="{axis_y}"/>')
        txt_cls = ' class="svg-bold"' if mark == 0 else ""
        tick_lbl = f"+{number(mark)}%" if mark > 0 else f"{number(mark)}%"
        out.append(f'<text{txt_cls} x="{mx:.1f}" y="{axis_y + 18}" text-anchor="middle">{tick_lbl}</text>')
    out.append(f'<line class="axis-line" x1="{left}" x2="{w - right}" y1="{axis_y}" y2="{axis_y}"/>')
    out.append(
        f'<text class="svg-sans" x="{w / 2:.1f}" y="{h - 6}" text-anchor="middle">'
        'Estimated change in daily electricity use (%)</text>'
    )

    # Shaded span of the ordinary years.
    span_x1, span_x2 = x(min_v), x(max_v)
    out.append(
        f'<rect x="{span_x1:.1f}" y="{crowd_y - 32}" width="{max(2.0, span_x2 - span_x1):.1f}" height="64" '
        f'rx="4" fill="var(--band)"/>'
    )
    out.append(
        f'<text class="svg-sans svg-halo" x="{left}" y="{crowd_y - 39}" text-anchor="start">'
        f'{n_fake} ordinary years ({yr_first} to {yr_last})</text>'
    )

    if span_x2 - span_x1 >= 100:
        out.append(
            f'<text class="svg-halo" x="{span_x1:.1f}" y="{crowd_y + 44}" text-anchor="start">'
            f'{min_yr}: {signed_pct(min_v)}</text>'
        )
        out.append(
            f'<text class="svg-halo" x="{span_x2:.1f}" y="{crowd_y + 44}" text-anchor="end">'
            f'{max_yr}: {signed_pct(max_v)}</text>'
        )

    # Active selection highlight ring (moved by JS).
    out.append(
        f'<circle id="placebo-ring" cx="{rx:.1f}" cy="{real_y}" r="11.5" fill="none" stroke="var(--dusk)" '
        'stroke-width="2" stroke-dasharray="3 2" opacity="1"/>'
    )

    # Ordinary-year dots.
    for yr, val, px, py in placed:
        tip = f"{yr} (ordinary year): {signed_pct(val)}\nMagnitude rank #{mag_ranks[yr]} of {len(all_points)}"
        out.append(
            f'<circle class="placebo-dot" cx="{px:.1f}" cy="{py:.1f}" r="5.5" fill="var(--blue)" fill-opacity="0.82" '
            f'stroke="var(--surface)" stroke-width="1.5" tabindex="0" role="button" data-year="{yr}" '
            f'aria-label="{escape(f"{yr} ordinary year {signed_pct(val)}")}" data-tip="{escape(tip)}"/>'
        )

    # 2026 mark, range whisker, and stem (single motion moment via JS/WAAPI).
    real_tip = f"2026 (treatment): {signed_pct(real_pct)}\nRange {signed_pct(low)} to {signed_pct(high)}"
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
        f'<circle class="placebo-dot" cx="{rx:.1f}" cy="{real_y}" r="7.5" fill="var(--dusk)" '
        f'stroke="var(--surface)" stroke-width="2.5" tabindex="0" role="button" data-year="2026" '
        f'aria-label="{escape(f"2026 treatment {signed_pct(real_pct)}")}" data-tip="{escape(real_tip)}"/>'
    )
    out.append(
        f'<text class="svg-dusk svg-halo" x="{label_x:.1f}" y="17" text-anchor="{label_anchor}">'
        f'2026: {signed_pct(real_pct)}</text>'
    )
    out.append(
        f'<text class="svg-halo" x="{label_x:.1f}" y="38" text-anchor="{label_anchor}">'
        f'90% range {signed_pct(low)} to {signed_pct(high)}</text>'
    )
    out.append("</g></svg>")

    controls = (
        '<div class="ctrl-row">'
        '<div class="key" style="margin:0">'
        '<span class="key-item"><span class="swatch" style="background:var(--dusk)"></span>Nov 2026 (treatment)</span>'
        f'<span class="key-item"><span class="swatch" style="background:var(--blue)"></span>{n_fake} ordinary years</span>'
        '</div>'
        '<div class="seg" role="group" aria-label="Order permutation strip">'
        '<button class="seg-btn" type="button" data-placebo-sort="effect" aria-pressed="true">Sort by effect size</button>'
        '<button class="seg-btn" type="button" data-placebo-sort="chrono" aria-pressed="false">Chronological</button>'
        '</div>'
        '</div>'
        '<div class="readout-grid" aria-live="polite">'
        '<div class="readout-cell"><span class="readout-k">Selected year</span>'
        '<span id="p-read-yr" class="readout-v is-2026">2026 (Treatment)</span></div>'
        '<div class="readout-cell"><span class="readout-k">Daily shift</span>'
        f'<span id="p-read-est" class="readout-v is-2026">{signed_pct(real_pct)}</span></div>'
        '<div class="readout-cell"><span class="readout-k">Magnitude rank</span>'
        f'<span id="p-read-rank" class="readout-v">#{mag_ranks[2026]} of {len(all_points)} by |shift|</span></div>'
        '<div class="readout-cell"><span class="readout-k">Randomization distribution</span>'
        f'<span id="p-read-cmp" class="readout-v">{as_large} of {n_fake} ordinary years >= |2026|</span></div>'
        '</div>'
    )
    perm_strip = (
        '<div class="perm-wrap">'
        '<div class="perm-head">'
        '<span>Permutation rank strip (2007\u20132026)</span>'
        '<span id="perm-order-note">Ordered by signed daily shift (most negative to most positive). Click any year.</span>'
        '</div>'
        '<div id="placebo-bars" class="perm-bars"></div>'
        f'<script id="placebo-data" type="application/json">{_safe_json(payload)}</script>'
        '</div>'
    )

    caption = (
        f"Ordinary years from {yr_first} to {yr_last} ranged from {signed_pct(min_v)} ({min_yr}) to "
        f"{signed_pct(max_v)} ({max_yr}). The 2026 estimate is {signed_pct(real_pct)} "
        f"(range {signed_pct(low)} to {signed_pct(high)}), with {as_large} of {n_fake} ordinary years "
        f"at least as large."
    )
    return (
        f'<figure><div class="chart-box">{controls}{"".join(out)}{perm_strip}</div>'
        f'<figcaption>{escape(caption)}</figcaption></figure>'
    )


def hour_chart(code, values, title, limit, cover, default_hour):
    """24-hour effect curve for one province with the fake-year band and synced cursor."""
    w, h, left, right, top_m, bottom = 460, 238, 52, 22, 18, 32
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
            f'<circle cx="{x(hr):.1f}" cy="{y(values[hr]):.1f}" r="3.8" fill="var(--dusk)" '
            f'stroke="var(--surface)" stroke-width="1.5"/>'
        )

    # Synchronized vertical cursor + active hour marker (driven by scrubber/hover/click).
    dx_init, dy_init = x(default_hour), y(values[default_hour])
    out.append(
        f'<line id="sync-line-{code}" class="sync-cursor" x1="{dx_init:.1f}" x2="{dx_init:.1f}" '
        f'y1="{top_m}" y2="{axis_y}"/>'
    )
    out.append(
        f'<circle id="sync-dot-{code}" class="sync-dot" cx="{dx_init:.1f}" cy="{dy_init:.1f}" r="5.5"/>'
    )

    step_w = (w - left - right) / 23
    for hr, val in enumerate(values):
        tip = f"{title}, {hr}:00\nEffect: {signed_pct(val)}\nFake-year band: \u00b1{limit:.2f}%"
        out.append(
            f'<rect class="hit" x="{x(hr) - step_w / 2:.1f}" y="{top_m}" width="{step_w:.1f}" '
            f'height="{h - top_m - bottom}" data-sync-hour="{hr}" data-tip="{escape(tip)}"/>'
        )
    out.append("</svg>")

    cap = (
        f"Lowest at {min_h}:00 ({signed_pct(values[min_h])}), "
        f"highest at {max_h}:00 ({signed_pct(values[max_h])})."
    )
    coords = {
        "values": [round(float(v), 4) for v in values],
        "xs": [round(x(hr), 2) for hr in range(len(values))],
        "ys": [round(y(val), 2) for val in values],
        "min_h": min_h,
        "max_h": max_h,
    }
    html = (
        f'<figure><div class="hour-card-head"><h3>{escape(title)}</h3>'
        f'<span id="hour-stat-{code}" class="hour-card-stat">{default_hour}:00 {signed_pct(values[default_hour])}</span>'
        f'</div><div class="chart-box">{"".join(out)}</div>'
        f'<figcaption>{escape(cap)}</figcaption></figure>'
    )
    return html, coords


def hourly_section(hourly):
    size = float(hourly["largest_fake_year_pct"].iloc[0])
    series = {region: list(hourly.loc[hourly["region"].eq(region), "pct"]) for region in SHAFFER}
    bc_min_h = min(range(len(series["BC"])), key=lambda i: series["BC"][i])
    bc_max_h = max(range(len(series["BC"])), key=lambda i: series["BC"][i])
    ab_max_h = max(range(len(series["AB"])), key=lambda i: series["AB"][i])
    default_hour = bc_min_h

    cards = []
    payload = {"limit": round(size, 4), "default_hour": default_hour}
    for region in SHAFFER:
        card_html, coords = hour_chart(region, series[region], NAMES[region], size, hourly["pct"], default_hour)
        cards.append(card_html)
        payload[region] = coords

    jump_specs = [(bc_min_h, f"{bc_min_h}:00 dip"), (bc_max_h, f"{bc_max_h}:00 dusk peak")]
    if ab_max_h not in (bc_min_h, bc_max_h):
        jump_specs.append((ab_max_h, f"{ab_max_h}:00 AB peak"))
    jump_html = "".join(
        f'<button type="button" class="jump-btn{" is-active" if hr == default_hour else ""}" '
        f'data-jump-hour="{hr}" aria-pressed="{"true" if hr == default_hour else "false"}">{escape(lbl)}</button>'
        for hr, lbl in jump_specs
    )

    bc_d, ab_d = series["BC"][default_hour], series["AB"][default_hour]
    margin = size - max(abs(bc_d), abs(ab_d))
    env_text = (
        f"{margin:.2f} pp inside \u00b1{size:.2f}%"
        if margin >= 0
        else f"{abs(margin):.2f} pp outside \u00b1{size:.2f}%"
    )

    scrubber = (
        '<div class="scrubber-panel">'
        '<div class="scrubber-top">'
        '<div class="scrubber-ctl">'
        '<label for="hour-scrubber">Scrub local hour (0:00\u201323:00)</label>'
        f'<input id="hour-scrubber" class="scrubber-range" type="range" min="0" max="23" step="1" '
        f'value="{default_hour}" aria-label="Local hour of day">'
        '</div>'
        f'<div class="jump-group" role="group" aria-label="Notable hours">{jump_html}</div>'
        '</div>'
        '<div class="readout-grid" aria-live="polite" style="margin-bottom:0">'
        f'<div class="readout-cell"><span class="readout-k">Local clock hour</span>'
        f'<span id="h-read-hr" class="readout-v">{default_hour}:00 local</span></div>'
        f'<div class="readout-cell"><span class="readout-k">BC shift</span>'
        f'<span id="h-read-bc" class="readout-v is-2026">{signed_pct(bc_d)}</span></div>'
        f'<div class="readout-cell"><span class="readout-k">Alberta shift</span>'
        f'<span id="h-read-ab" class="readout-v is-2026">{signed_pct(ab_d)}</span></div>'
        f'<div class="readout-cell"><span class="readout-k">Placebo envelope (\u00b1{size:.2f}%)</span>'
        f'<span id="h-read-env" class="readout-v">{escape(env_text)}</span></div>'
        '</div>'
        f'<script id="hourly-data" type="application/json">{_safe_json(payload)}</script>'
        '</div>'
    )
    return (
        f'<p class="muted">Percent change at each local clock hour. Inside the shaded band (&plusmn;{size:.2f}%), '
        '2026 is no more extreme than the largest hourly shift seen in any fake year. Drag the scrubber or click any '
        'hour to compare BC and Alberta simultaneously.</p>'
        '<div class="key">'
        f'<span class="key-item"><span class="swatch-band"></span>Fake-year band (&plusmn;{size:.2f}%)</span>'
        '<span class="key-item"><span class="swatch" style="background:var(--dusk)"></span>Nov 2026 hourly shift</span>'
        '</div>'
        f'{scrubber}<div class="hour-grid">{"".join(cards)}</div>'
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
    w, left, right_col, step = 500, 178, 68, 36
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
            out.append(f'<line class="axis-line" x1="0" x2="{w}" y1="{y - step / 2:.1f}" y2="{y - step / 2:.1f}"/>')
        txt_cls = "svg-sans svg-bold" if i == 0 else "svg-sans svg-ink"
        num_cls = "svg-bold" if i == 0 else "svg-ink"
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
        out.append(f'<text class="{num_cls}" x="{w - 2}" y="{y + 4}" text-anchor="end">{signed_pct(val)}</text>')
        out.append(
            f'<rect class="hit" x="{left}" y="{y - 14}" width="{plot_right - left}" height="28" '
            f'data-tip="{escape(tip)}"/>'
        )
    out.append("</svg>")
    return f'<div class="chart-box">{"".join(out)}</div>'


def _loo_strip_svg(loo, main_pct):
    """Compact horizontal lollipop strip showing leave-one-out sensitivity around the main estimate."""
    vals = [v for _, v in loo] + [main_pct]
    lo_v, hi_v = min(vals), max(vals)
    pad = max(0.08, (hi_v - lo_v) * 0.25)
    marks = ticks(lo_v - pad, hi_v + pad, count=5)
    w, h, left, right = 540, 126, 32, 32
    base_y, dot_y = 78, 52

    def x(val):
        return left + (val - marks[0]) * (w - left - right) / (marks[-1] - marks[0])

    rx = x(main_pct)
    aria = (
        f"Leave-one-out estimates across {len(loo)} dropped years span {signed_pct(min(v for _, v in loo))} "
        f"to {signed_pct(max(v for _, v in loo))}, centered around the full estimate {signed_pct(main_pct)}."
    )
    out = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{escape(aria)}">']
    for mark in marks:
        mx = x(mark)
        cls = "zero" if mark == 0 else "grid"
        lbl = f"+{number(mark)}%" if mark > 0 else f"{number(mark)}%"
        out.append(
            f'<line class="{cls}" x1="{mx:.1f}" x2="{mx:.1f}" y1="24" y2="{base_y}"/>'
            f'<text x="{mx:.1f}" y="{base_y + 18}" text-anchor="middle">{lbl}</text>'
        )
    out.append(f'<line class="axis-line" x1="{left}" x2="{w - right}" y1="{base_y}" y2="{base_y}"/>')

    # Shaded spread of the 19 LOO estimates.
    min_x, max_x = x(min(v for _, v in loo)), x(max(v for _, v in loo))
    out.append(
        f'<rect x="{min_x:.1f}" y="{dot_y - 14}" width="{max(2.0, max_x - min_x):.1f}" height="28" '
        'rx="3" fill="var(--band)"/>'
    )
    # Main estimate reference stem.
    out.append(
        f'<line x1="{rx:.1f}" x2="{rx:.1f}" y1="20" y2="{base_y}" '
        'stroke="var(--dusk)" stroke-width="2" stroke-dasharray="4 3"/>'
    )
    out.append(
        f'<text class="svg-dusk svg-halo" x="{rx:.1f}" y="14" text-anchor="middle">'
        f'Full sample: {signed_pct(main_pct)}</text>'
    )

    # Beeswarm lanes for LOO dots so close values never hide behind each other.
    placed = []
    lanes = (0, -9, 9, -18, 18)
    for yr, val in sorted(loo, key=lambda item: (item[1], item[0])):
        px = x(val)
        chosen = dot_y
        for dy in lanes:
            py = dot_y + dy
            if all((px - ox) ** 2 + (py - oy) ** 2 >= 9.0 ** 2 for _, _, ox, oy in placed):
                chosen = py
                break
        placed.append((yr, val, px, chosen))

    for yr, val, px, py in placed:
        tip = f"Without {yr}: {signed_pct(val)}\nDelta vs full: {signed_pct(val - main_pct)}"
        out.append(
            f'<line x1="{px:.1f}" x2="{px:.1f}" y1="{py:.1f}" y2="{base_y}" '
            'stroke="var(--blue)" stroke-opacity="0.28" stroke-width="1"/>'
        )
        out.append(
            f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3.8" fill="var(--blue)" stroke="var(--surface)" '
            f'stroke-width="1.2" tabindex="0" role="button" data-loo-year="{yr}" '
            f'data-loo-val="{signed_pct(val)}" aria-label="{escape(f"Without {yr}: {signed_pct(val)}")}" '
            f'data-tip="{escape(tip)}"/>'
        )
    out.append(
        f'<text class="svg-sans" x="{w / 2:.1f}" y="{h - 4}" text-anchor="middle">'
        'Estimated daily change when dropping one comparison year (%)</text>'
    )
    out.append("</svg>")
    return "".join(out)


def _donor_weights_html(weights_text):
    parts = [p.strip() for p in weights_text.split(",") if p.strip()]
    parsed = []
    for part in parts:
        m = DONOR_ITEM.match(part)
        if m:
            parsed.append((m.group(1), float(m.group(2)), part))
    if not parsed:
        return f'<span class="donor-raw">{escape(weights_text)}</span>'
    total = sum(w for _, w, _ in parsed) or 1.0
    segs = "".join(
        f'<span class="donor-seg donor-seg-{i % 4}" style="width:{(w / total) * 100:.2f}%" '
        f'title="{escape(raw)}"></span>'
        for i, (_, w, raw) in enumerate(parsed)
    )
    legend = "".join(
        f'<span class="donor-item"><span class="donor-dot donor-seg-{i % 4}"></span>{escape(raw)}</span>'
        for i, (_, _, raw) in enumerate(parsed)
    )
    return (
        f'<div class="donor-bar" role="img" aria-label="{escape(weights_text)}">{segs}</div>'
        f'<div class="donor-legend">{legend}</div>'
    )


def checks_section(checks, synth, main_pct):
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
        lo_min = min(v for _, v in loo)
        lo_max = max(v for _, v in loo)
        items = "".join(
            f'<li><button type="button" class="loo-btn" data-loo-year="{yr}" data-loo-val="{signed_pct(val)}" aria-pressed="false">'
            f'<span class="loo-year">Without {yr}</span><span class="loo-val">{signed_pct(val)}</span></button></li>'
            for yr, val in loo
        )
        loo_html = (
            '<h3>Leaving out one year at a time</h3>'
            '<div class="loo-wrap">'
            f'<div class="loo-head"><span>Stability across all {len(loo)} leave-one-out drops: '
            f'<strong>{signed_pct(lo_min)} to {signed_pct(lo_max)}</strong></span>'
            f'<span id="loo-readout" class="mono" aria-live="polite">Full sample: {signed_pct(main_pct)}</span></div>'
            f'{_loo_strip_svg(loo, main_pct)}'
            f'<ul class="loo-grid">{items}</ul>'
            '</div>'
        )

    sc_rows = "".join(
        f'<tr><th scope="row">{escape(NAMES.get(str(r.region), str(r.region)))}</th>'
        f'<td class="num">{signed_pct(float(r.pct))}</td>'
        f'<td class="num">{float(r.pre_rmse_pct):.2f}%</td>'
        f'<td class="weights">{_donor_weights_html(str(r.weights))}</td></tr>'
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

    csv_links = " ".join(f'<a href="tableau/{name}.csv">{name}.csv</a>' for name, _, _ in SOURCES)
    full_tables = "".join(
        f"<h3>{escape(name)}</h3><p class=\"muted\">{escape(text)}. From <code>{escape(model)}</code>.</p>"
        + html_table(tables[name].drop(columns="data_label"), f"{name} table")
        for name, text, model in SOURCES
    )

    theme_icon = (
        '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.5" aria-hidden="true">'
        '<circle cx="8" cy="8" r="4"/>'
        '<path d="M8 1.5v1.5M8 13v1.5M1.5 8H3M13 8h1.5M3.4 3.4l1.1 1.1M11.5 11.5l1.1 1.1M12.6 3.4l-1.1 1.1M4.5 11.5l-1.1 1.1"/>'
        '</svg>'
    )

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light dark">
<meta name="theme-color" content="#F8FAFC" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#0B1120" media="(prefers-color-scheme: dark)">
<meta name="theme-color" content="#F8FAFC">
<meta name="description" content="Did staying on daylight time change electricity use in BC and Alberta?">
<title>Last Clock Change</title>
<link rel="icon" href="data:,">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:wght@400;500;600&family=IBM+Plex+Sans:wght@400;500;600;700&family=Source+Serif+4:opsz,wght@8..60,400;8..60,600;8..60,700&display=swap">
<script>{THEME_INIT}</script>
<style>{CSS}</style>
</head>
<body>
<a class="skip" href="#main">Skip to main content</a>
<div class="wrap">
<header class="masthead">
  <p class="masthead-note"><strong>Last Clock Change</strong>, Western Canada electricity demand study (Nov 2026)</p>
  <button id="theme-toggle" class="theme-btn" type="button" aria-pressed="false" aria-label="Switch color theme">
    {theme_icon}<span class="theme-lbl">Dark theme</span>
  </button>
</header>
<main id="main">
{banner}
<h1>Did staying on daylight time change electricity use in BC and Alberta?</h1>
<p class="lead">On 1 November 2026 most of BC and Alberta stayed on daylight time. Most of Ontario went back an hour,
so it serves as the comparison.</p>
{answer_block(headline, tables["fake_years"])}
{spec_bar(tables["fake_years"])}

<section aria-labelledby="sec-crowd">
<h2 id="sec-crowd">2026 among the 19 ordinary years</h2>
<p class="muted">The same model was run 19 times pretending each earlier year was the clock change. If 2026 sits inside
that crowd, ordinary years move just as much; if it sits outside, there is a shift to report.</p>
{placebo_chart(tables["fake_years"], top)}
</section>

<section aria-labelledby="sec-hourly">
<h2 id="sec-hourly">Effect by hour of the local day</h2>
{hourly_section(hourly)}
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
{checks_section(tables["checks"], tables["synthetic_control"], float(top["daily_pct"]))}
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
  <li>It can only find large effects. &ldquo;Effect found&rdquo; needed more than {ORDINARY["found"]:.2f}% in size, and earlier
  research expected 1 to 2%. The range is too wide for &ldquo;No meaningful effect&rdquo; to be called either. Both were written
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
