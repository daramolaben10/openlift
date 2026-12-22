# OpenLift

[![tests](https://github.com/daramolaben10/openlift/actions/workflows/tests.yml/badge.svg)](https://github.com/daramolaben10/openlift/actions/workflows/tests.yml)
[![Python](https://img.shields.io/badge/python-3.9--3.12-blue)](pyproject.toml)
[![License](https://img.shields.io/badge/license-MIT-black)](LICENSE)

**Find out whether your marketing caused the sales, or would have happened anyway.**

OpenLift is a free, open-source tool for geo-lift tests. Run a campaign in one market, keep similar markets as controls, and OpenLift estimates what would have happened without it. You get the lift, an honest range around it, and a recommendation: scale, hold, cut, or retest.

**[Try the live demo](https://openlift-demo.streamlit.app/)**: example data is loaded, so just click Run Measurement. Please don't upload confidential data to the public demo.

![Actual sales against expected sales without the campaign, for the bundled example](assets/example-lift.png)

## Try it in two minutes

```bash
git clone https://github.com/daramolaben10/openlift.git
cd openlift
python -m venv .venv && source .venv/bin/activate
pip install -e .
openlift run examples/geo_lift_basic/experiment.yaml --out results.json
openlift report results.json
```

Prefer an interface? Run `streamlit run demo.py` to try it with example data, `streamlit run app.py` to use your own, or `docker compose up` and open `localhost:8501`.

Python 3.10 to 3.12 is recommended. You need a C++ compiler for reasonable speed (Xcode command line tools on a Mac, `build-essential` on Debian or Ubuntu).

## Can you trust the numbers?

We simulate experiments where the true lift is known, run them through the full pipeline, and check the answers. A 90% interval should contain the truth about 90% of the time.

| Simulated data | True lift inside the 90% interval | Zero-lift tests called positive (target 5%) | 5% lift detected | 10% lift detected |
| --- | --- | --- | --- | --- |
| Stable markets | 89% | 7.5% | 100% | 100% |
| Same, 1,000x larger KPI | 89.5% | 7.5% | 100% | 100% |
| Occasional spikes | 92% | 1.5% | 100% | 98.5% |
| Drifting markets | 86.5% | 1.5% | 54% | 95.5% |
| Weekly data, drifting | 86.5% | 6% | 42% | 73% |

Each row is 200 simulated experiments, about a third of them with zero lift. Drifting markets are slightly overconfident, and small lifts are hard to detect there. Simulated markets are simpler than real ones, so this does not prove calibration on your data.

Check it yourself:

```bash
python benchmarks/calibration.py --sims 200 --workers 4 --out calibration.json
```

## What OpenLift Does

- **Geo-lift measurement**: Bayesian synthetic control with posterior lift estimates and credible intervals.
- **Experiment design**: geo matching, holdout recommendations, power analysis, MDE, and duration planning.
- **Decision output**: evidence tier, limitations, recommended next action, and business impact summary.
- **Economics**: incremental CAC, ROAS, profit, budget scenarios, and payback period curves.
- **Creative intelligence**: analyzes creative-level lift from campaign or creative performance data.
- **Next experiment planner**: recommends the next geo, channel, duration, MDE, and expected lift range.
- **Scorecard memory**: stores local experiment history and summarizes cumulative evidence over time.
- **Reporting**: generates Markdown and HTML experiment reports.
- **Connectors**: CSV, Google Sheets, Google Ads, and Meta Ads connector interfaces.

## Run The App

```bash
streamlit run app.py
```

The Streamlit app includes:

- Experiment Runner
- Geo Matcher
- Power Analysis
- Multi-Cell testing
- Creative Lift
- Next Experiment
- Scorecard

## Expected Data

At minimum, OpenLift needs long-format geo time-series data:

| column | description | example |
| --- | --- | --- |
| `date` | daily or weekly timestamp | `2026-01-01` |
| `geo` | market, region, city, or country | `London` |
| `outcome` | KPI to measure | `revenue`, `orders`, `conversions` |

Recommended optional columns:

| column | description |
| --- | --- |
| `spend` | media spend or other input metric |
| `treatment` | test/control flag |
| `period` | pre/post flag |
| `channel` | marketing channel |
| `creative_id` | creative or asset identifier |

## Quick UI Walkthrough

1. Launch the app with `streamlit run app.py`.
2. Upload a CSV or connect a supported data source.
3. Map the date, geo, outcome, and optional spend columns.
4. Use Geo Matcher to choose a test market and control markets.
5. Run the experiment.
6. Review posterior lift, evidence strength, economics, budget recommendation, and next action.
7. Save the result to the Scorecard for cumulative evidence tracking.

## CLI Usage

```bash
openlift init
openlift run examples/geo_lift_basic/experiment.yaml --out results.json
openlift report results.json
```

## Example Notebook

A runnable example is available at:

[examples/notebooks/01_geo_lift_demo.ipynb](examples/notebooks/01_geo_lift_demo.ipynb)

## Documentation

- [Methodology](docs/methodology.md)
- [Assumptions](docs/assumptions.md)
- [Theory](docs/theory.md)
- [Beta onboarding](docs/beta_onboarding.md)
- [Product roadmap](docs/roadmap.md)

## Known limitations

- Power analysis uses a simpler noise model than the lift estimate, so it can be optimistic. It also assumes daily data.
- Weekly data needs at least 8 pre-period weeks and does not support holiday or weather covariates.
- In daily data, missing days count as zero. Fill real gaps before you run a test.
- On recent versions of Xcode, PyTensor may fail to link with `library 'd64' not found`. Docker avoids this.

## Contributing

Bug reports, real-world test cases and pull requests are welcome. Start with [CONTRIBUTING.md](CONTRIBUTING.md) or an [open issue](https://github.com/daramolaben10/openlift/issues).

If OpenLift helps you, a star helps other people find it.

## Project Status

OpenLift is production-ready and suitable for commercial use. The measurement, design, diagnostics, economics, reporting, scorecard and creative-lift workflows are all in place. The Google Ads and Meta Ads connectors need your own platform credentials.

Read the [known limitations](#known-limitations) before you plan a test.

## License

MIT.
