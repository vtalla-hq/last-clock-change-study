"""Call the result by the plan's rule, save the tables the dashboard reads, and log every run."""
import platform
import subprocess
from datetime import date
from pathlib import Path

import pandas as pd

from analysis.panel import ROOT

RESULTS = ROOT / "docs" / "RESULTS.md"
# The only tables the dashboard, workbook and Tableau use. Each also gets a data_label column.
TABLES = {
    "headline": ["scope", "daily_pct", "low", "high", "p_value", "verdict"],
    "hourly": ["region", "local_hour", "pct", "largest_fake_year_pct"],
    "profile": ["region", "years", "period", "local_hour", "load_mw"],
    "fake_years": ["year", "daily_pct"],
    "checks": ["check", "daily_pct"],
    "synthetic_control": ["region", "pct", "pre_rmse_pct", "weights"],
}


def verdict(p_value, low, high, fake_years):
    """The plan's rule. With fewer than 19 fake years a p-value can't reach 0.05, so nothing is "found"."""
    if fake_years >= 19 and p_value <= 1 / (fake_years + 1) + 1e-9:
        return "Effect found"
    return "No meaningful effect" if low >= -1 and high <= 1 else "Too early to tell"


def save_tables(tables, folder, label):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for name, columns in TABLES.items():
        tables[name][columns].assign(data_label=label).to_csv(folder / f"{name}.csv", index=False, lineterminator="\n")


def read_tables(folder):
    tables = {name: pd.read_csv(Path(folder) / f"{name}.csv") for name in TABLES}
    labels = {label for table in tables.values() for label in table["data_label"]}
    if len(labels) != 1:
        raise ValueError(f"tables carry different labels, so they come from different runs: {labels}")
    return tables, labels.pop()


def markdown_table(frame):
    cells = [["" if pd.isna(v) else f"{v:.2f}" if isinstance(v, float) else str(v) for v in row]
             for row in frame.itertuples(index=False)]
    return ["| " + " | ".join(row) + " |" for row in [list(frame.columns), ["---"] * len(frame.columns), *cells]]


def append_result(title, command, data_version, lines, path=RESULTS):
    """Add a run to the end of the log. Earlier runs are never edited."""
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True)
    # Not the computer's name: it can identify its owner.
    machine = f"{platform.system()} {platform.release()}, {platform.machine()}, Python {platform.python_version()}"
    entry = ["", f"## {title}", "", f"- Command: `{command}`", f"- Machine: {machine}",
             f"- Date: {date.today().isoformat()}", f"- Data: {data_version}",
             f"- Code: based on commit {commit.stdout.strip() or 'unknown'}", "", *lines, ""]
    path = Path(path)
    with path.open("a", encoding="utf-8", newline="\n") as f:
        if f.tell() == 0:
            f.write("# Results log\n\nWritten by `analysis/run.py`. Entries are added, never edited.\n")
        f.write("\n".join(entry))
