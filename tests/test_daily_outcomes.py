import pandas as pd
import pytest

from openlift.core.design import PowerAnalysis
from openlift.core.features import make_features
from openlift.core.io import load_data, pivot_outcomes
from openlift.core.pipeline import run_geo_lift_df


def panel(freq="D", periods=30):
    return pd.DataFrame(
        [
            (day, geo, i + offset)
            for i, day in enumerate(pd.date_range("2024-01-01", periods=periods, freq=freq))
            for geo, offset in [("Test", 0), ("Control", 10), ("Control2", 20)]
        ],
        columns=["date", "geo", "outcome"],
    )


def power(data):
    return PowerAnalysis(data, "date", "geo", "outcome").simulate_power(
        "Test", ["Control"], 0.2, lookback_days=14, test_duration_days=7, simulations=2
    )


def test_weekly_input_is_rejected_before_measurement(monkeypatch):
    def unexpected_fit(*args, **kwargs):
        pytest.fail("Weekly input reached model construction")

    monkeypatch.setattr("openlift.core.pipeline.build_model", unexpected_fit)
    with pytest.raises(ValueError, match=r"Pre-period requires daily data.*2024-01-02"):
        run_geo_lift_df(
            panel(freq="7D"), "Test", ["Control", "Control2"],
            "2024-01-01", "2024-01-14", "2024-01-15", "2024-01-28",
        )


def test_weekly_input_is_rejected_before_power():
    # There are enough observed rows to run, but they are weeks, not days.
    with pytest.raises(ValueError, match=r"Power analysis requires daily data.*2024-01-02"):
        power(panel(freq="7D"))


def test_missing_control_day_is_not_zero():
    df = panel()
    mask = (df.date == "2024-01-16") & (df.geo == "Control")
    sparse = df.loc[~mask]
    with pytest.raises(ValueError, match=r"Post-period.*2024-01-16 \(Control\)"):
        run_geo_lift_df(
            sparse, "Test", ["Control", "Control2"],
            "2024-01-01", "2024-01-14", "2024-01-15", "2024-01-28",
        )
    with pytest.raises(ValueError, match=r"Power analysis.*2024-01-16 \(Control\)"):
        power(sparse)


def test_explicit_zero_stays_zero_and_power_runs():
    df = panel()
    df = pd.concat([df, pd.DataFrame(
        [(pd.Timestamp("2024-01-10"), "Unselected", float("nan"))],
        columns=df.columns,
    )], ignore_index=True)
    wide = pivot_outcomes(df, "date", "geo", "outcome")
    dates = pd.to_datetime(["2024-01-01", "2024-01-14", "2024-01-15", "2024-01-28"])
    y_pre, *_ = make_features(wide, "Test", ["Control"], *dates)
    assert y_pre[0] == 0
    assert len(y_pre) == 14
    assert 0 <= power(df)["power"] <= 1


def test_csv_duplicate_null_outcomes_stay_missing(tmp_path):
    df = panel()
    mask = (df.date == "2024-01-01") & (df.geo == "Test")
    df.loc[mask, "outcome"] = float("nan")
    df = pd.concat([df, df.loc[mask]], ignore_index=True)
    csv = tmp_path / "daily.csv"
    df.to_csv(csv, index=False)
    wide = load_data(str(csv), "date", "geo", "outcome")
    assert pd.isna(wide.loc["2024-01-01", "Test"])
    dates = pd.to_datetime(["2024-01-01", "2024-01-14", "2024-01-15", "2024-01-28"])
    with pytest.raises(ValueError, match=r"Pre-period.*2024-01-01 \(Test\)"):
        make_features(wide, "Test", ["Control"], *dates)


@pytest.mark.parametrize("freq, expected_exit", [("7D", 1), ("D", 0)])
def test_power_cli_validates_csv_cadence(tmp_path, freq, expected_exit):
    from typer.testing import CliRunner
    from openlift.cli.main import app

    csv = tmp_path / "geo.csv"
    panel(freq=freq, periods=80).to_csv(csv, index=False)
    result = CliRunner().invoke(app, [
        "design", "power", "--data", str(csv), "--target", "Test",
        "--controls", "Control", "--duration", "14", "--simulations", "2",
    ])
    assert result.exit_code == expected_exit, result.output
    if expected_exit:
        assert "Power analysis requires daily data" in result.output
        assert "Estimated Power" not in result.output
    else:
        assert "Estimated Power" in result.output


def test_bundled_daily_example_loads():
    from pathlib import Path
    from openlift.core.experiment import load_experiment_config

    example = Path(__file__).resolve().parents[1] / "examples" / "geo_lift_basic"
    config = load_experiment_config(example / "experiment.yaml")
    data = config.data
    exp = config.experiment
    wide = load_data(example / data.path, data.date_col, data.geo_col, data.outcome_col)
    y_pre, _, _, y_post, *_ = make_features(
        wide, exp.test_geo, exp.control_geos,
        pd.Timestamp(exp.pre_period.start_date), pd.Timestamp(exp.pre_period.end_date),
        pd.Timestamp(exp.post_period.start_date), pd.Timestamp(exp.post_period.end_date),
    )
    assert (len(y_pre), len(y_post)) == (92, 21)
