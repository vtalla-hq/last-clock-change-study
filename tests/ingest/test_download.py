import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "ingest"))
import download as d

GOOD = b"Date,Hour,Demand\n" + b"2026-01-01,1,100\n" * 50


@pytest.fixture
def web(tmp_path, monkeypatch):
    """One fake source; set web['body'] to change what the site serves."""
    state = {"body": GOOD, "raw": tmp_path}
    monkeypatch.setattr(d, "RAW", tmp_path)
    monkeypatch.setattr(d, "sources", lambda *a: [("src", "csv", "http://x", 20)])
    monkeypatch.setattr(d, "bch_yearly", lambda years: [])
    monkeypatch.setattr(d, "fetch", lambda url: state["body"])
    return state


def results(web):
    return [line.split(",")[2] for line in (web["raw"] / "manifest.csv").read_text().splitlines()[1:]]


def test_revision_is_kept_beside_the_original(web, monkeypatch):
    now = datetime(2026, 1, 1, tzinfo=timezone.utc)
    assert d.save(web["raw"], "src", "csv", GOOD, now, None)[0] == "new"
    assert d.save(web["raw"], "src", "csv", GOOD + b"x", now, None)[0] == "new"
    assert sorted(len(p.read_bytes()) for p in (web["raw"] / "src").iterdir()) == [len(GOOD), len(GOOD) + 1]


def test_same_content_is_not_saved_twice(web):
    d.main(force=True)
    d.main(force=True)
    assert results(web) == ["new", "unchanged"]
    assert len(list((web["raw"] / "src").iterdir())) == 1


def test_error_page_fails_loudly_and_is_retried(web):
    web["body"] = b"<html>Sorry, page not found</html>" * 20
    assert d.main() == 1
    web["body"] = GOOD
    assert d.main() == 0  # a failure must not count as "done for today"
    assert results(web) == ["failed", "new"]


def test_not_due_is_skipped(web):
    d.main()
    d.main()
    assert results(web) == ["new"]


def test_january_still_fetches_last_year():
    names = [s[0] for s in d.sources(datetime(2027, 1, 5))]
    assert {"ieso_demand_2026", "ieso_demand_2027", "hfed_qc_2026_12", "hfed_qc_2027_01"} <= set(names)


def test_names_are_unique():
    names = [s[0] for s in d.sources(datetime(2026, 12, 26), backfill=True)]
    assert len(names) == len(set(names))


def test_live_mode_skips_slow_sources(web):
    d.main(live=True)
    assert results(web) == []  # the fake source is a daily one


def test_weather_history_has_no_missing_year_at_any_station():
    names = [s[0] for s in d.sources(datetime(2026, 12, 26), backfill=True)]
    assert set(d.OLD_STATIONS) == set(d.STATIONS)
    for place in d.STATIONS:
        years = {int(n[-4:]) for n in names if n.startswith(f"eccc_{place}_")}
        assert years == set(range(2007, 2027)), place


def test_daily_run_skips_weather_history():
    assert sum(s[0].startswith("eccc_") for s in d.sources(datetime(2026, 12, 26))) == len(d.STATIONS)
