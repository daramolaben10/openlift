# Contributing to OpenLift

Bug reports, ideas, test cases and pull requests are all welcome. New here? Look for issues labelled [good first issue](https://github.com/daramolaben10/openlift/labels/good%20first%20issue).

If the README or docs confused you, that is a bug in the docs. Please open an issue and tell us where you got stuck.

## Set up

```bash
git clone https://github.com/YOUR-USERNAME/openlift.git
cd openlift
python -m venv .venv && source .venv/bin/activate
pip install -e . pytest
pytest
```

## Make a change

1. Create a branch: `git checkout -b my-change`
2. Make the change and add a test for it.
3. Run `pytest`.
4. Open a pull request. The same tests run automatically on Python 3.10 to 3.12.

Small pull requests get reviewed faster. For anything large, open an issue first so we can agree on the approach.

## Changing the statistical model

Run the calibration check and include the before and after numbers in your pull request:

```bash
python benchmarks/calibration.py --sims 200 --workers 4 --out calibration.json
```

## Where things live

| Path | What it does |
| --- | --- |
| `openlift/core/model_pymc.py` | The Bayesian model |
| `openlift/core/inference.py` | Turns the fitted model into lift and intervals |
| `openlift/core/design.py` | Geo matching and power analysis |
| `openlift/cli/main.py` | The command line |
| `app.py` | The Streamlit app |

Contributions are licensed under the [MIT License](LICENSE).
