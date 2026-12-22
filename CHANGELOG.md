# Changelog

## Unreleased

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

### Added

- `benchmarks/calibration.py`, a reproducible check of interval coverage.

### Changed

- Added posterior lift distribution output and Streamlit visualization.
- Added Next Experiment recommendation workflow.
- Added persistent incrementality scorecard memory.
- Added holdout geo recommendations.
- Added payback period and LTV/payback curve support.
- Improved Creative Intelligence column inference and aggregation.
- Added HTML report visual summary.
