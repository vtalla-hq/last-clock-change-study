import json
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
    html = (out / "index.html").read_text(encoding="utf-8")
    assert LABEL in html
    assert 'class="banner-synthetic"' in html
    book = load_workbook(out / "last_clock_change.xlsx")
    assert book["About"]["A2"].value == LABEL
    assert all(book[name]["A1"].value == LABEL for name in results.TABLES)
    for name in results.TABLES:
        assert set(pd.read_csv(out / "tableau" / f"{name}.csv")["data_label"]) == {LABEL}


def test_outputs_carry_the_saved_numbers(demo):
    tables, _ = results.read_tables(demo / "data" / "results_synthetic")
    top = tables["headline"].iloc[0]
    html = (demo / "out" / "index.html").read_text(encoding="utf-8")
    assert f"{top['daily_pct']:+.2f}%" in html
    sheet = load_workbook(demo / "out" / "last_clock_change.xlsx")["hourly"]
    shown = [row[2] for row in sheet.iter_rows(min_row=3, values_only=True)]
    assert shown == pytest.approx(list(tables["hourly"]["pct"]))
    assert len(tables["hourly"]) == 48 and len(tables["profile"]) == 3 * 2 * 2 * 24


@pytest.mark.parametrize(("verdict_name", "daily_pct", "low", "high", "p_value", "expected", "forbidden"), [
    ("Effect found", 2.15, 1.05, 3.25, 0.05, "No ordinary year among the 19 earlier years", "proved"),
    ("No meaningful effect", 0.12, -0.75, 0.95, 0.80, "stays inside one percent either way", "proved"),
    ("Too early to tell", 0.29, -1.60, 1.40, 0.50, "Ordinary years move about this much", "proved"),
])
def test_page_text_for_each_verdict(demo, verdict_name, daily_pct, low, high, p_value, expected, forbidden):
    tables, _ = results.read_tables(demo / "data" / "results_synthetic")
    headline = tables["headline"].copy()
    headline.loc[0, ["daily_pct", "low", "high", "p_value", "verdict"]] = [daily_pct, low, high, p_value, verdict_name]
    modified = {**tables, "headline": headline}
    html = build.page(modified, "Primary window; sha256 test")
    assert f"<strong>{verdict_name}.</strong>" in html
    assert expected in html
    assert forbidden not in html.lower()
    for token in (f"{daily_pct:+.2f}%", f"{low:+.2f}%", f"{high:+.2f}%", f"p = {p_value:.2f}"):
        assert token in html
    assert 'class="banner-synthetic"' not in html
    assert "Primary window; sha256 test" in html


def test_page_numbers_equal_tables(demo):
    tables, _ = results.read_tables(demo / "data" / "results_synthetic")
    html = (demo / "out" / "index.html").read_text(encoding="utf-8")
    for row in tables["headline"].itertuples(index=False):
        assert f"{row.daily_pct:+.2f}%" in html
    for row in tables["fake_years"].itertuples(index=False):
        assert str(int(row.year)) in html
        assert f"{row.daily_pct:+.2f}%" in html
    for row in tables["checks"].itertuples(index=False):
        assert f"{row.daily_pct:+.2f}%" in html
    for row in tables["synthetic_control"].itertuples(index=False):
        assert f"{row.pct:+.2f}%" in html
        assert f"{row.pre_rmse_pct:.2f}%" in html
    band = tables["hourly"]["largest_fake_year_pct"].iloc[0]
    assert f"{band:.2f}%" in html
    for val in build.SHAFFER.values():
        assert f"{val:+.2f}%" in html


def test_vercel_redirects_sample_to_root():
    config = json.loads((results.ROOT / "site" / "vercel.json").read_text(encoding="utf-8"))
    redirects = {(r["source"], r["destination"], r["permanent"]) for r in config["redirects"]}
    assert ("/sample", "/", True) in redirects
    assert ("/sample/(.*)", "/", True) in redirects
    assert all(h["source"] != "/sample/(.*)" for h in config["headers"])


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
