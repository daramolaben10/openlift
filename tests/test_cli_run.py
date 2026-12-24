import json

from typer.testing import CliRunner

from openlift.cli import main


def test_run_reports_progress_without_changing_json(tmp_path, monkeypatch):
    out = tmp_path / "results.json"
    results = {"experiment": "example", "metrics": {"lift_pct_mean": 0.1}}

    def fit(config):
        print("sampling")
        return results

    clock = iter([10.0, 12.5])
    monkeypatch.setattr(main, "perf_counter", lambda: next(clock))
    monkeypatch.setattr(main, "run_geo_lift", fit)
    monkeypatch.setattr(main, "print_summary", lambda data: None)
    result = CliRunner().invoke(main.app, ["run", "experiment.yaml", "--out", str(out)])

    assert result.exit_code == 0, result.output
    before, after = result.output.split("sampling")
    assert "Fitting the model" in before
    assert "first run" in before
    assert "Finished in 2.5 seconds." in after
    assert out.read_text() == json.dumps(results, indent=2)


def test_run_does_not_report_completion_on_failure(tmp_path, monkeypatch):
    out = tmp_path / "results.json"

    def fail(config):
        raise ValueError("invalid experiment")

    monkeypatch.setattr(main, "run_geo_lift", fail)
    result = CliRunner().invoke(main.app, ["run", "experiment.yaml", "--out", str(out)])

    assert result.exit_code == 1
    assert "Error: invalid experiment" in result.output
    assert "Finished in" not in result.output
    assert not out.exists()
