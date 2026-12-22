"""Regression tests for interval calibration. The full check is benchmarks/calibration.py."""

import arviz as az
import numpy as np
import pandas as pd
import pytest
import xarray as xr

from openlift.core.design import GeoMatcher
from openlift.core.diagnostics import DataValidator
from openlift.core.features import infer_step_days, make_features
from openlift.core.inference import compute_lift
from openlift.core.pipeline import run_geo_lift_df


def _posterior(sigma, rho=0.0, n=4000, y_loc=100.0, y_scale=10.0):
    one = (("chain", "draw"), np.zeros((1, n)))
    fill = lambda v: (("chain", "draw"), np.full((1, n), float(v)))
    return az.InferenceData(
        posterior=xr.Dataset({
            "alpha": one,
            "trend": one,
            "beta": (("chain", "draw", "k"), np.zeros((1, n, 2))),
            "dow_effect": (("chain", "draw", "d"), np.zeros((1, n, 7))),
            "sigma": fill(sigma),
            "nu": fill(1e6),
            "rho": fill(rho),
        }),
        constant_data=xr.Dataset({"y_loc": y_loc, "y_scale": y_scale}),
    )


def _lift(idata, days=16, **kw):
    zeros = np.zeros(days, dtype=int)
    pre = dict(y_pre=np.full(30, 100.0), X_pre=np.zeros((30, 2)), dow_pre=np.zeros(30, dtype=int))
    return compute_lift(idata, np.full(days, 100.0), np.zeros((days, 2)), zeros, **{**pre, **kw})


def _width(metrics):
    lo, hi = metrics["incremental_outcome_hdi_90"]
    return hi - lo


def test_interval_includes_observation_noise():
    # Sum of 16 independent days with sd 0.5 * 10 has sd 20, so a 90% width of ~65.8
    assert _width(_lift(_posterior(sigma=0.5))) == pytest.approx(65.8, rel=0.06)


def test_autocorrelated_noise_widens_the_interval():
    assert _width(_lift(_posterior(0.5, rho=0.7))) > 2 * _width(_lift(_posterior(0.5)))


def test_last_residual_carries_into_the_counterfactual():
    y_pre = np.full(30, 100.0)
    y_pre[-1] = 120.0
    m = _lift(_posterior(1e-6, rho=0.5), y_pre=y_pre)
    assert m["incremental_outcome_mean"] == pytest.approx(-20 * (1 - 0.5**16), rel=1e-3)
    # After a 10-day gap the shock has almost entirely decayed
    m = _lift(_posterior(1e-6, rho=0.5), y_pre=y_pre, steps_ahead=np.arange(11, 27))
    assert abs(m["incremental_outcome_mean"]) < 0.05


def _experiment(scale=1.0, freq="D", n_pre=60, n_post=14, lift=0.1):
    rng = np.random.default_rng(7)
    n = n_pre + n_post
    dates = pd.date_range("2024-01-01", periods=n, freq=freq)
    base = 100 + 5 * np.sin(np.arange(n) / 5)
    frames = []
    for geo in ["T", "A", "B"]:
        y = base + rng.normal(0, 1, n)
        if geo == "T":
            y[n_pre:] *= 1 + lift
        frames.append(pd.DataFrame({"date": dates, "geo": geo, "outcome": y * scale}))
    d = [x.strftime("%Y-%m-%d") for x in dates]
    return pd.concat(frames), (d[0], d[n_pre - 1], d[n_pre], d[-1])


def _run(**kw):
    df, periods = _experiment(**kw)
    return run_geo_lift_df(df, "T", ["A", "B"], *periods, draws=300, tune=300)["metrics"]


def test_result_does_not_depend_on_outcome_units():
    small, large = _run(scale=1), _run(scale=10_000)
    assert small["lift_pct_mean"] == pytest.approx(0.10, abs=0.03)
    assert large["lift_pct_mean"] == pytest.approx(small["lift_pct_mean"], abs=0.005)
    assert large["predicted_outcome_mean"] == pytest.approx(
        10_000 * small["predicted_outcome_mean"], rel=0.01
    )


def test_weekly_data_recovers_lift():
    m = _run(freq="7D", n_pre=40, n_post=6)
    assert m["lift_pct_mean"] == pytest.approx(0.10, abs=0.03)


def _wide(freq, n):
    idx = pd.date_range("2024-01-03", periods=n, freq=freq)
    return pd.DataFrame({g: np.arange(n) + 10.0 for g in "TAB"}, index=idx)


def _features(wide, *periods, **kw):
    return make_features(wide, "T", ["A", "B"], *map(pd.Timestamp, periods), **kw)


def test_weekly_dates_are_not_padded_with_zero_days():
    # Period bounds deliberately do not line up with the data's weekday
    y_pre, _, _, y_post, *_ = _features(
        _wide("7D", 20), "2024-01-01", "2024-03-31", "2024-04-01", "2024-05-15"
    )
    assert len(y_pre) == 13 and len(y_post) == 7
    assert (y_pre > 0).all() and (y_post > 0).all()


def test_frequency_detection():
    weekly = pd.date_range("2024-01-01", periods=10, freq="7D")
    assert infer_step_days(weekly) == 7
    assert infer_step_days(weekly.delete(4)) == 7
    assert infer_step_days(pd.date_range("2024-01-01", periods=10)) == 1


def test_weekly_limits_are_explicit():
    periods = ("2024-01-01", "2024-03-31", "2024-04-01", "2024-05-15")
    with pytest.raises(ValueError, match="pre-period weeks"):
        _features(_wide("7D", 20), "2024-03-01", *periods[1:])
    with pytest.raises(ValueError, match="daily data"):
        _features(_wide("7D", 20), *periods, country_code="GB")


def test_weekly_data_is_not_reported_as_gappy():
    df, _ = _experiment(freq="7D", n_pre=20, n_post=6)
    warnings = DataValidator(df, "date", "geo", "outcome").evaluate()["warnings"]
    assert not any("gaps" in w for w in warnings)


def test_match_score_does_not_depend_on_outcome_units():
    score = lambda k: dict(
        GeoMatcher(_experiment(scale=k)[0], "date", "geo", "outcome").find_controls("T")
    )["A"]
    assert score(1) == pytest.approx(score(10_000))
    assert score(1) < 0.6
