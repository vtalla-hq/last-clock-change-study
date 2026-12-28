from datetime import date

import pandas as pd
import pytest

from analysis import panel as p
from analysis import run
from analysis.synthetic import date_zero, make_panel


@pytest.fixture(scope="module")
def made_up():
    return make_panel(years=range(2025, 2027))


@pytest.fixture
def saved(made_up, tmp_path):
    path = tmp_path / "panel.parquet"
    made_up.assign(local_date=made_up["local_date"].dt.date, is_treated_province=True,
                   descriptive_sunset_local_hour=17.0).to_parquet(path)
    return path


def test_sealed_rows_are_not_loaded(saved):
    loaded = p.load_panel(saved)
    assert loaded["local_date"].max() == pd.Timestamp("2026-10-31")
    assert loaded.loc[loaded["year"] == 2025, "days_from_change"].max() == 28  # past years are whole


def test_only_an_explicit_true_unseals(saved):
    assert p.load_panel(saved, unseal=True)["local_date"].max() > pd.Timestamp("2026-11-01")
    for almost in ("yes", 1, "False"):
        assert p.load_panel(saved, unseal=almost)["local_date"].max() <= pd.Timestamp("2026-10-31")


def test_sealed_rows_from_elsewhere_are_refused(made_up):
    with pytest.raises(p.SealedDataError):
        p.require_sealed(made_up)


def test_daylight_and_treatment_columns_never_reach_the_model(saved):
    assert list(p.study_window(p.load_panel(saved)).columns) == p.MODEL_COLUMNS


@pytest.mark.parametrize("damage", [
    lambda d: pd.concat([d, d.head(1)]),
    lambda d: d.assign(load_mw=d["load_mw"].where(d.index != 5, 0.0)),
    lambda d: d.assign(load_mw=d["load_mw"].where(d.index != 5)),
    lambda d: d.assign(days_from_change=d["days_from_change"].where(d.index != 5, 0)),
    lambda d: d.assign(local_hour=d["local_hour"] + 1),
    lambda d: d.head(0),
])
def test_damaged_panels_are_refused(made_up, damage):
    p.check_panel(made_up)
    with pytest.raises(ValueError):
        p.check_panel(damage(made_up))


def test_windows(made_up):
    window = p.study_window(made_up)
    assert sorted(set(window["days_from_change"])) == [*range(-28, 0), *range(1, 29)]
    early = p.pre_check_window(made_up)
    assert set(early.loc[early["is_after"], "days_from_change"]) == set(range(-28, 0))
    assert set(early.loc[~early["is_after"], "days_from_change"]) == set(range(-56, -28))


def test_hours_without_weather_are_dropped(made_up):
    gap = made_up.assign(heating_degrees_24h=made_up["heating_degrees_24h"].where(made_up["days_from_change"] != 3))
    assert 3 not in set(p.study_window(gap)["days_from_change"])


def test_a_half_arrived_window_is_refused(made_up):
    p.require_complete(made_up, ["BC", "AB"])
    with pytest.raises(ValueError, match="BC has 1343 of 1344"):
        p.require_complete(made_up.drop(made_up.query("region == 'BC' and year == 2026").index[-1]), ["BC"])
    blank = made_up.copy()  # the model drops hours without weather, so they count as missing
    blank.loc[blank.query("region == 'BC' and year == 2026").index[-24:], "heating_degrees_24h"] = None
    with pytest.raises(ValueError, match="BC has 1320 of 1344 usable"):
        p.require_complete(blank, ["BC"])


def test_date_zero():
    assert [date_zero(y) for y in (2007, 2020, 2026)] == [date(2007, 11, 4), date(2020, 11, 1), date(2026, 11, 1)]


def test_final_refuses_before_opening_any_file(monkeypatch):
    def unfinished(*_, **__):
        raise NotImplementedError("not written yet")

    def opened(*_, **__):
        raise AssertionError("sealed data was opened")

    monkeypatch.setattr(run.main_effect, "estimate_effect", unfinished)
    monkeypatch.setattr(run, "load_panel", opened)
    monkeypatch.setattr(run, "load_hours", opened)
    with pytest.raises(SystemExit, match="not written yet"):
        run.main(["final", "--unseal"])
    with pytest.raises(SystemExit):
        run.main(["final"])


def test_final_refuses_code_that_misses_a_planted_effect(monkeypatch):
    def always_zero(window, treated=("BC", "AB"), **_):
        zero = pd.DataFrame({"region": treated, "daily_pct": 0.0})
        return run.main_effect.Effect(0.0, zero, None)

    fakes = run.main_effect.FakeDates(pd.DataFrame({"year": range(2007, 2026)}), 1.0, 0.0, 0.0)
    with pytest.raises(SystemExit, match="misses an effect"):
        run.check_model(always_zero, lambda window: fakes)
