"""What analysis/main_effect.py must do, checked on made-up data with a known answer.

The owner writes that file (docs/OWNER_TASK.md), so these are skipped. Delete each skip line to switch a part on.
"""
import numpy as np
import pandas as pd
import pytest

from analysis.main_effect import estimate_effect, fake_date_test
from analysis.panel import pre_check_window, study_window
from analysis.synthetic import make_panel

part_1 = pytest.mark.skip(reason="OWNER BUILDS: estimate_effect, docs/OWNER_TASK.md part 1")
part_2 = pytest.mark.skip(reason="OWNER BUILDS: fake_date_test, docs/OWNER_TASK.md part 2")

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


@part_1
def test_recovers_each_planted_hourly_effect(planted):
    hourly = estimate_effect(planted).hourly.set_index(["region", "local_hour"])["pct"]
    assert len(hourly) == 48
    for region, effects in PLANTED.items():
        assert hourly[region].sort_index().to_numpy() == pytest.approx(100 * np.expm1(effects), abs=0.8)


@part_1
def test_daily_effect_is_weighted_by_load_and_the_headline_is_the_simple_average(planted):
    effect = estimate_effect(planted)
    daily = effect.by_region.set_index("region")["daily_pct"]
    for region, effects in PLANTED.items():
        assert daily[region] == pytest.approx(daily_answer(planted, region, effects), abs=0.4)
        estimated = effect.hourly[effect.hourly["region"] == region].sort_values("local_hour")["pct"].to_numpy()
        assert daily[region] == pytest.approx(daily_answer(planted, region, np.log1p(estimated / 100)), abs=1e-6)
    assert effect.daily_pct == pytest.approx(daily.mean())


@part_1
def test_no_effect_gives_nearly_zero():
    effect = estimate_effect(study_window(make_panel(noise=0.004, seed=12)))
    assert abs(effect.daily_pct) < 0.3
    assert effect.hourly["pct"].abs().max() < 0.8


@part_1
def test_uses_the_arguments_for_who_and_when():
    window = study_window(make_panel({"ON_EX_NW": 0.04}, years=range(2019, 2027), event_year=2023, noise=0.004))
    effect = estimate_effect(window, treated=("ON_EX_NW",), comparison="QC", event_year=2023)
    assert effect.daily_pct == pytest.approx(100 * np.expm1(0.04), abs=0.6)
    assert list(effect.by_region["region"]) == ["ON_EX_NW"]


@part_1
def test_uses_is_after_and_leaves_its_input_alone():
    window = pre_check_window(make_panel({"BC": 0.2, "AB": 0.2}, noise=0.004, seed=13))
    copy = window.copy()
    assert abs(estimate_effect(window).daily_pct) < 0.5  # nothing was planted before the change
    pd.testing.assert_frame_equal(window, copy)


@pytest.fixture(scope="module")
def noisy():
    """Provinces that drift apart a little every November, as real ones do."""
    return {e: study_window(make_panel({"BC": e, "AB": e}, wiggle=0.004, seed=21)) for e in (0.0, 0.06)}


@part_2
def test_a_large_effect_beats_every_fake_year(noisy):
    test = fake_date_test(noisy[0.06])
    assert list(test.placebos["year"]) == list(range(2007, 2026))
    assert test.p_value == pytest.approx(1 / 20)
    assert test.placebos["daily_pct"].abs().max() < 3
    assert (test.placebos["max_abs_hourly_pct"] >= test.placebos["daily_pct"].abs()).all()


@part_2
def test_no_effect_is_not_called_unusual(noisy):
    test = fake_date_test(noisy[0.0])
    assert test.p_value > 0.05
    assert test.low < 0 < test.high


@part_2
def test_p_value_and_range_follow_the_plan(noisy):
    real, test = estimate_effect(noisy[0.0]).daily_pct, fake_date_test(noisy[0.0])
    sizes = test.placebos["daily_pct"].abs()
    assert test.p_value == pytest.approx((1 + (sizes >= abs(real)).sum()) / 20)
    reach = np.percentile(sizes, 90)
    assert (test.low, test.high) == pytest.approx((real - reach, real + reach))


@part_2
def test_fake_years_never_see_the_real_event(noisy):
    with_effect, without = (fake_date_test(noisy[e]).placebos for e in (0.06, 0.0))
    pd.testing.assert_frame_equal(with_effect, without)
