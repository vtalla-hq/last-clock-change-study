"""What analysis/main_effect.py must do, checked on made-up data with a known answer."""
import numpy as np
import pandas as pd
import pytest
import statsmodels.formula.api as smf

from analysis.main_effect import estimate_effect, fake_date_test
from analysis.panel import pre_check_window, study_window
from analysis.synthetic import make_panel

HOURS = np.arange(24)
PLANTED = {"BC": 0.03 * np.sin(HOURS * np.pi / 12) - 0.01, "AB": np.where(HOURS == 8, 0.10, 0.01)}


def daily_answer(window, region, log_effects, event_year=2026):
    """Hourly percentages averaged with the region's usual after-change load at each hour as weights."""
    usual = window[window["region"].eq(region) & window["is_after"] & window["year"].ne(event_year)]
    load = usual.groupby("local_hour")["load_mw"].mean()
    return 100 * float((np.expm1(log_effects) * load).sum() / load.sum())


@pytest.fixture(scope="module")
def planted():
    return study_window(make_panel(PLANTED, noise=0.004, seed=11))


def test_recovers_each_planted_hourly_effect(planted):
    hourly = estimate_effect(planted).hourly.set_index(["region", "local_hour"])["pct"]
    assert len(hourly) == 48
    for region, effects in PLANTED.items():
        assert hourly[region].sort_index().to_numpy() == pytest.approx(100 * np.expm1(effects), abs=0.8)


def test_daily_effect_is_weighted_by_load_and_the_headline_is_the_simple_average(planted):
    effect = estimate_effect(planted)
    daily = effect.by_region.set_index("region")["daily_pct"]
    for region, effects in PLANTED.items():
        assert daily[region] == pytest.approx(daily_answer(planted, region, effects), abs=0.4)
        estimated = effect.hourly[effect.hourly["region"] == region].sort_values("local_hour")["pct"].to_numpy()
        assert daily[region] == pytest.approx(daily_answer(planted, region, np.log1p(estimated / 100)), abs=1e-6)
    assert effect.daily_pct == pytest.approx(daily.mean())


def test_no_effect_gives_nearly_zero():
    effect = estimate_effect(study_window(make_panel(noise=0.004, seed=12)))
    assert abs(effect.daily_pct) < 0.3
    assert effect.hourly["pct"].abs().max() < 0.8


def test_uses_the_arguments_for_who_and_when():
    window = study_window(make_panel({"ON_EX_NW": 0.04}, years=range(2019, 2027), event_year=2023, noise=0.004))
    effect = estimate_effect(window, treated=("ON_EX_NW",), comparison="QC", event_year=2023)
    assert effect.daily_pct == pytest.approx(100 * np.expm1(0.04), abs=0.6)
    assert list(effect.by_region["region"]) == ["ON_EX_NW"]


def test_uses_is_after_and_leaves_its_input_alone():
    window = pre_check_window(make_panel({"BC": 0.2, "AB": 0.2}, noise=0.004, seed=13))
    copy = window.copy()
    assert abs(estimate_effect(window).daily_pct) < 0.5  # nothing was planted before the change
    pd.testing.assert_frame_equal(window, copy)


def test_matches_the_plan_written_as_one_regression():
    """The slow, literal version of the plan's formula. Rows are missing at random, so every term has to matter."""
    window = study_window(make_panel({"BC": -0.02, "AB": 0.03}, years=range(2019, 2023), event_year=2022))
    window = window[window["region"].ne("QC")].sample(frac=0.6, random_state=5)
    late = window["is_after"] & window["year"].eq(2022)
    literal = smf.ols(
        "np.log(load_mw) ~ C(region):C(year):C(local_hour) + C(region):is_after:C(local_hour)"
        " + C(year):is_after:C(local_hour) + C(region):heating_degrees_24h + C(region):cooling_degrees_24h"
        " + C(weekday):C(region) + is_holiday + bc:C(local_hour) + ab:C(local_hour) - 1",
        window.assign(is_after=window["is_after"].astype(float), is_holiday=window["is_holiday"].astype(float),
                      bc=(late & window["region"].eq("BC")).astype(float),
                      ab=(late & window["region"].eq("AB")).astype(float))).fit()
    hourly = estimate_effect(window, event_year=2022).hourly.set_index(["region", "local_hour"])["pct"]
    for region in ("BC", "AB"):
        expected = [literal.params[f"{region.lower()}:C(local_hour)[{h}]"] for h in HOURS]
        assert hourly[region].to_numpy() == pytest.approx(100 * np.expm1(expected), abs=1e-6)


def test_refuses_an_event_year_with_a_missing_hour(planted):
    hole = planted.eval("region == 'ON_EX_NW' and year == 2026 and is_after and local_hour == 3")
    with pytest.raises(ValueError, match="2026"):
        estimate_effect(planted[~hole])


@pytest.fixture(scope="module")
def noisy():
    """Provinces that drift apart a little every November, as real ones do."""
    return {e: study_window(make_panel({"BC": e, "AB": e}, wiggle=0.004, seed=21)) for e in (0.0, 0.06)}


@pytest.fixture(scope="module")
def fakes(noisy):
    return {e: fake_date_test(window) for e, window in noisy.items()}


def test_a_large_effect_beats_every_fake_year(fakes):
    test = fakes[0.06]
    assert list(test.placebos["year"]) == list(range(2007, 2026))
    assert test.p_value == pytest.approx(1 / 20)
    assert test.placebos["daily_pct"].abs().max() < 3
    assert (test.placebos["max_abs_hourly_pct"] >= test.placebos["daily_pct"].abs()).all()


def test_no_effect_is_not_called_unusual(fakes):
    test = fakes[0.0]
    assert test.p_value > 0.05
    assert test.low < 0 < test.high


def test_p_value_and_range_follow_the_plan(noisy, fakes):
    real, test = estimate_effect(noisy[0.0]).daily_pct, fakes[0.0]
    sizes = test.placebos["daily_pct"].abs()
    assert test.p_value == pytest.approx((1 + (sizes >= abs(real)).sum()) / 20)
    reach = np.percentile(sizes, 90)
    assert (test.low, test.high) == pytest.approx((real - reach, real + reach))


def test_fake_years_never_see_the_real_event(fakes):
    pd.testing.assert_frame_equal(fakes[0.06].placebos, fakes[0.0].placebos)
