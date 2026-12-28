from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from analysis import checks, synthetic_control
from analysis.panel import SealedDataError, pre_check_window, require_sealed, study_window
from analysis.synthetic import make_panel

DONORS = synthetic_control.DONORS


@pytest.fixture(scope="module")
def panel():
    return make_panel(years=range(2017, 2027))


def past(panel):
    return panel[panel["year"] < 2026]


def test_yearly_gap_finds_a_planted_shift_in_its_own_year():
    shifted = make_panel({"ON_EX_NW": 0.05}, years=range(2019, 2026), event_year=2023, noise=0.001)
    plain = make_panel(years=range(2019, 2026), event_year=2023, noise=0.001)
    gaps = [checks.yearly_gap(study_window(t), "ON_EX_NW", "QC").set_index("year")["gap_pct"] for t in (shifted, plain)]
    difference = gaps[0] - gaps[1]
    assert difference[2023] == pytest.approx(5, abs=0.5)
    assert difference.drop(2023).abs().max() < 1e-9


def test_yearly_gap_refuses_the_event_year(panel):
    with pytest.raises(ValueError, match="before 2026"):
        checks.yearly_gap(study_window(panel), "BC", "ON_EX_NW")


def test_yearly_gap_pre_trend_ignores_what_happens_after_the_change():
    tables = [make_panel({"BC": e}, years=range(2020, 2026), event_year=2024) for e in (0.0, 0.2)]
    one, two = (checks.yearly_gap(pre_check_window(t), "BC", "ON_EX_NW") for t in tables)
    pd.testing.assert_frame_equal(one, two)


def test_price_check_drops_the_dearest_hours_everywhere(panel):
    kept = checks.drop_price_hours(panel)
    full = panel[panel["days_from_change"].between(-28, 28)]
    for year in (2018, 2026):
        ab, ab_kept = (t[t["region"].eq("AB") & t["year"].eq(year)] for t in (full, kept))
        assert len(ab_kept) == pytest.approx(0.95 * len(ab), abs=1)
        assert ab_kept["price_cad_mwh"].max() < ab["price_cad_mwh"].nlargest(60).min()
        assert len(kept[kept["region"].eq("BC") & kept["year"].eq(year)]) == len(ab_kept)


def test_price_check_needs_prices(panel):
    with pytest.raises(ValueError, match="without a price"):
        checks.drop_price_hours(panel.assign(price_cad_mwh=np.nan))


def test_every_check_reaches_the_model_with_the_right_table(panel):
    calls = []

    def recorder(window, treated=("BC", "AB"), comparison="ON_EX_NW", event_year=None):
        calls.append((window, treated, comparison, event_year))
        return SimpleNamespace(daily_pct=float(len(calls)))

    names = list(checks.run_checks(panel, recorder)["check"])
    seen = dict(zip(names, calls, strict=True))
    assert {c[3] for c in calls} == {2026}
    assert seen["Provinces moved together before the change"][0]["days_from_change"].max() == -1
    window, treated, comparison, _ = seen["Fake treatment: Ontario against Quebec"]
    assert (treated, comparison, window["year"].min()) == (("ON_EX_NW",), "QC", 2019)
    assert not {2020, 2021} & set(seen["Without 2020 and 2021"][0]["year"])
    assert {f"Without {y}" for y in range(2017, 2026)} < set(names) and "Without 2026" not in names
    assert all(2026 in set(c[0]["year"]) for c in calls)
    assert seen["Alberta without its dearest 5% of hours"][1] == ("AB",)


def test_a_failed_check_is_reported_and_the_rest_survive(panel):
    result = checks.run_checks(panel.assign(price_cad_mwh=np.nan), lambda *_, **__: SimpleNamespace(daily_pct=1.0))
    failed = result[result["daily_pct"].isna()]
    assert len(result) > 10 and list(failed["check"].str.contains("FAILED: AB has hours without a price")) == [True]


# ---- Synthetic control ----

def blend_hours(effect=0.0, event_year=2025, seed=1, cold_snap=0.0):
    """BC is an exact blend of two donors, so the right weights are known. Its own weather comes on top."""
    hours = make_panel(regions=DONORS, years=range(2019, event_year + 1), noise=0.005, seed=seed, wiggle=0.01)
    wide = np.log(hours.pivot(index=["year", "days_from_change", "local_date", "local_hour"], columns="region",
                              values="load_mw"))
    # Flat within the day, so daily averages blend exactly as the hours do.
    wide = wide.groupby(["year", "days_from_change", "local_date"]).transform("mean")
    years, days = (wide.index.get_level_values(n) for n in ("year", "days_from_change"))
    late = (years == event_year) & (days > 0)
    wide["BC"] = 0.7 * wide["QC"] + 0.3 * wide["ON_TORONTO"] - 1 + effect * late
    heating = pd.DataFrame(0.0, wide.index, wide.columns)
    if cold_snap:
        by_day = np.random.default_rng(seed).normal(10, 6, len(wide) // 24)
        heating["BC"] = np.repeat(by_day, 24) + cold_snap * late
        wide["BC"] += 0.008 * heating["BC"]
    hours = np.exp(wide).stack().rename("load_mw").reset_index()
    return hours.assign(heating_degrees_24h=heating.stack().to_numpy())


@pytest.mark.parametrize("effect", [0.0, 0.04])
def test_synthetic_control_recovers_the_blend_and_the_effect(effect):
    result = synthetic_control.synthetic_control(blend_hours(effect), "BC", event_year=2025)
    assert result.weights["QC"] == pytest.approx(0.7, abs=0.01)
    assert result.weights["ON_TORONTO"] == pytest.approx(0.3, abs=0.01)
    assert result.weights.sum() == pytest.approx(1, abs=1e-3)
    assert result.pct == pytest.approx(100 * np.expm1(effect), abs=0.05)
    assert result.pre_rmse_pct < 0.05


def test_a_cold_snap_after_the_change_is_not_called_an_effect():
    hours = blend_hours(0.04, cold_snap=10.0)  # the cold alone adds about 8%
    result = synthetic_control.synthetic_control(hours, "BC", event_year=2025)
    assert result.pct == pytest.approx(100 * np.expm1(0.04), abs=0.7)


def test_synthetic_control_reports_a_bad_fit():
    hours = blend_hours()
    noise = np.random.default_rng(0).normal(0, 0.1, 400)
    odd = hours["region"].eq("BC") & hours["year"].eq(2025)
    hours.loc[odd, "load_mw"] *= np.exp(noise[hours.loc[odd, "days_from_change"] + 56])
    assert synthetic_control.synthetic_control(hours, "BC", event_year=2025).pre_rmse_pct > 5


def test_synthetic_control_skips_short_days_and_donors_without_a_log():
    hours = blend_hours()
    hours.loc[hours["region"].eq("ON_BRUCE") & hours["year"].eq(2022), "load_mw"] = -5.0
    hole = hours.eval("region == 'QC' and year == 2019 and days_from_change == 8 and local_hour == 13")
    assert hole.sum() == 1
    result = synthetic_control.synthetic_control(hours[~hole], "BC", event_year=2025)
    assert "ON_BRUCE" not in result.weights
    assert result.weights["QC"] == pytest.approx(0.7, abs=0.01)


def test_northwest_is_never_a_donor():
    assert "ON_NORTHWEST" not in DONORS and len(DONORS) == 10


def test_load_hours_works_out_years_and_stays_sealed(tmp_path):
    dates = pd.to_datetime(["2025-09-07", "2025-11-02", "2026-01-15", "2026-10-31", "2026-11-02"])
    path = tmp_path / "hours.parquet"
    weather = tmp_path / "weather.parquet"
    pd.DataFrame({"region": ["BC", "QC"] * 5, "local_date": dates.repeat(2).date, "hour_start_utc": dates.repeat(2),
                  "load_mw": 1.0}).to_parquet(path)
    pd.DataFrame({"region": ["BC", "QC"] * 5, "hour_utc": dates.repeat(2),
                  "heating_degrees_24h": [3.0, 9.0] * 5}).to_parquet(weather)
    rows = synthetic_control.load_hours(path, weather)
    assert dict(zip(rows["region"], rows["heating_degrees_24h"], strict=True)) == {"BC": 3.0, "QC": 9.0}
    rows = rows[rows["region"] == "BC"]
    require_sealed(rows)
    assert list(rows["year"]) == [2025, 2025, 2025, 2026]
    assert list(rows["days_from_change"]) == [-56, 0, 74, -1]
    with pytest.raises(SealedDataError):
        require_sealed(synthetic_control.load_hours(path, weather, unseal=True))
