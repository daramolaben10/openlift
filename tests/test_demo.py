from pathlib import Path

from streamlit.testing.v1 import AppTest

DEMO = str(Path(__file__).resolve().parents[1] / "demo.py")


def test_demo_measures_example_and_keeps_visitors_separate(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("OPENLIFT_DEMO", "1")  # restored afterwards; demo.py sets it too
    at = AppTest.from_file(DEMO, default_timeout=240).run()
    assert not at.exception
    assert list(at.radio[0].options) == ["Example data", "CSV Upload"]
    assert not any("key" in t.label.lower() for t in at.text_input)

    next(b for b in at.button if b.label == "Run Measurement").click().run()
    assert not at.exception and not at.error
    metrics = {m.label: m.value for m in at.metric}
    assert 180 < float(metrics["Incremental Lift (Y)"]) < 240  # true value is 210
    assert metrics["Completed"] == "1"

    other = AppTest.from_file(DEMO, default_timeout=60).run()
    assert {m.label: m.value for m in other.metric}["Completed"] == "0"
    assert not (tmp_path / ".openlift").exists()


def test_demo_does_not_serve_a_stale_example_file():
    # A redeploy can change the example file while Streamlit's cache survives
    from unittest.mock import patch
    import pandas as pd

    real = pd.read_csv
    old = lambda *a, **k: real(*a, **k).assign(geo=lambda d: d["geo"].replace("Birmingham", "Old City"))
    with patch("pandas.read_csv", old):
        assert "Old City" in AppTest.from_file(DEMO, default_timeout=60).run().selectbox(key="run_test").options
    fresh = AppTest.from_file(DEMO, default_timeout=60).run()
    assert "Old City" not in fresh.selectbox(key="run_test").options
