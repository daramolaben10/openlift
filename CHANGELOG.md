# Changelog

## Unreleased

- Add `demo.py`, a public demo with example data that saves nothing and asks for no credentials.
- Show actual against expected outcome in the app, and a real histogram of the lift.
- Use UK cities in the example data, templates and app defaults.
- Include daily expected values in the results as `expected_without_campaign`.

## 3.1.0 - 2026-12-22

### Fixed

Results from earlier versions should be re-run: intervals were too narrow and
could be badly wrong for outcomes above roughly 100 per day.

- Standardise the outcome before fitting. Fixed-scale priors previously broke the model on larger KPIs.
- Include observation noise in the counterfactual, so intervals are posterior predictive as documented.
- Model autocorrelated errors and a linear trend relative to controls.
- Support weekly data without padding the missing days with zeros.
- Normalise DTW match scores. Raw distances almost always triggered the "poor match" downgrade.
- Score match quality on the pre-period only, so the campaign cannot affect it.
- Fix the bundled example config, which was not valid YAML.
- Fix `openlift design match` and `openlift design power`, which crashed on every dataset.
- Fix the app crashing on the results page with new installs (pyarrow 26 needs NumPy 2).
- Default the app to usable test dates.
- Install the Gemini and Anthropic packages the app imports, and document an install that provides the `openlift` command.

### Added

- `benchmarks/calibration.py`, a reproducible check of interval coverage.
- Tests on every pull request, for Python 3.10 to 3.12.

### Changed

- Added posterior lift distribution output and Streamlit visualization.
- Added Next Experiment recommendation workflow.
- Added persistent incrementality scorecard memory.
- Added holdout geo recommendations.
- Added payback period and LTV/payback curve support.
- Improved Creative Intelligence column inference and aggregation.
- Added HTML report visual summary.
