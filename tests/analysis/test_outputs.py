import re

import pandas as pd
import pytest
from openpyxl import load_workbook

from analysis import results, run
from analysis.synthetic import LABEL
from dashboard import build


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    folder = tmp_path_factory.mktemp("demo")
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(run, "ROOT", folder)
        run.demo()
    build.build(folder / "data" / "results_synthetic", folder / "out")
    return folder


@pytest.mark.parametrize(("p", "low", "high", "years", "call"), [
    (0.05, 0.2, 2.0, 19, "Effect found"),
    (0.10, 0.2, 2.0, 19, "Too early to tell"),
    (0.50, -0.9, 0.9, 19, "No meaningful effect"),
    (0.50, -1.1, 0.5, 19, "Too early to tell"),
    (0.10, 2.0, 4.0, 9, "Too early to tell"),  # beats all 9, but 9 fake years can't show 0.05
])
def test_verdict_follows_the_plan(p, low, high, years, call):
    assert results.verdict(p, low, high, years) == call


def test_results_log_only_grows(tmp_path):
    log = tmp_path / "RESULTS.md"
    results.append_result("One", "cmd one", "panel sha256 abc", ["first"], log)
    before = log.read_text(encoding="utf-8")
    results.append_result("Two", "cmd two", "panel sha256 def", ["second"], log)
    after = log.read_text(encoding="utf-8")
    assert after.startswith(before) and after.count("# Results log") == 1
    for needed in ("`cmd two`", "Machine: ", "Date: 20", "panel sha256 def", "Code: based on commit"):
        assert needed in after[len(before):]


def test_every_output_says_the_data_is_made_up(demo):
    out = demo / "out"
    assert LABEL in (out / "index.html").read_text(encoding="utf-8")
    book = load_workbook(out / "last_clock_change.xlsx")
    assert book["About"]["A2"].value == LABEL
    assert all(book[name]["A1"].value == LABEL for name in results.TABLES)
    for name in results.TABLES:
        assert set(pd.read_csv(out / "tableau" / f"{name}.csv")["data_label"]) == {LABEL}


def test_outputs_carry_the_saved_numbers(demo):
    tables, _ = results.read_tables(demo / "data" / "results_synthetic")
    top = tables["headline"].iloc[0]
    assert f"{top['daily_pct']:+.2f}%" in (demo / "out" / "index.html").read_text(encoding="utf-8")
    sheet = load_workbook(demo / "out" / "last_clock_change.xlsx")["hourly"]
    shown = [row[2] for row in sheet.iter_rows(min_row=3, values_only=True)]
    assert shown == pytest.approx(list(tables["hourly"]["pct"]))
    assert len(tables["hourly"]) == 48 and len(tables["profile"]) == 3 * 2 * 2 * 24


def test_tables_from_different_runs_are_refused(demo):
    folder = demo / "data" / "results_synthetic"
    tables, _ = results.read_tables(folder)
    mixed = demo / "mixed"
    results.save_tables(tables, mixed, "one")
    tables["checks"].assign(data_label="two").to_csv(mixed / "checks.csv", index=False)
    with pytest.raises(ValueError, match="different runs"):
        results.read_tables(mixed)


def test_memo_template_has_no_numbers():
    text = (results.ROOT / "dashboard" / "memo_template.md").read_text(encoding="utf-8")
    allowed = re.sub(r"\b(2026|2017|1 November|28 days)\b", "", text)
    assert not re.search(r"\d", allowed)
