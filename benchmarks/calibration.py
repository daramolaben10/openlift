"""
Check OpenLift's intervals against simulated experiments with a known answer.

Each run simulates markets, injects a true lift of 0%, 5% or 10% into the test
market, runs the full pipeline, and records whether the 90% interval contained
the truth.

    python benchmarks/calibration.py --sims 200 --workers 10 --out benchmarks/calibration_results.json

A calibrated model scores about 90% coverage, and calls about 5% of zero-effect
tests positive at P(lift > 0) >= 95%. The simulated markets are simplifications:
passing here does not prove calibration on your own data.
"""

import argparse
import json
import logging
import multiprocessing as mp
import warnings
from collections import defaultdict

import numpy as np
import pandas as pd

LIFTS = [0.0, 0.05, 0.10]
CONTROLS = ["C1", "C2", "C3"]


def ar1(rng, n, rho, sd):
    e = np.empty(n)
    e[0] = rng.normal(0, sd)
    for t in range(1, n):
        e[t] = rho * e[t - 1] + rng.normal(0, sd * np.sqrt(1 - rho**2))
    return e


def example(rng, n):
    """Same process as examples/make_data.py: shared trend, independent noise."""
    t = np.arange(n)
    base = 100 + 0.1 * t + 10 * np.sin(2 * np.pi * t / 7)
    return [base + rng.normal(0, 5) + rng.normal(0, 2, n) for _ in range(4)]


def drifting(rng, n):
    """Shared random-walk demand, uneven exposure to it, multi-day local shocks."""
    t = np.arange(n)
    demand = np.cumsum(rng.normal(0, 1, n))
    return [
        5000 * rng.uniform(0.5, 1.5)
        * (1 + 0.01 * rng.uniform(0.7, 1.3) * demand
           + 0.08 * np.sin(2 * np.pi * t / 7) + ar1(rng, n, 0.6, 0.04))
        for _ in range(4)
    ]


def heavy_tailed(rng, n):
    """Stable markets with occasional large spikes."""
    t = np.arange(n)
    shared = rng.normal(0, 0.03, n)
    return [
        800 * rng.uniform(0.5, 1.5)
        * (1 + shared + 0.05 * np.sin(2 * np.pi * t / 7) + 0.02 * rng.standard_t(3, n))
        for _ in range(4)
    ]


def scaled(fn, k):
    return lambda rng, n: [k * s for s in fn(rng, n)]


# name -> (generator, frequency, pre points, post points)
SCENARIOS = {
    "example": (example, "D", 92, 21),
    "example_x1000": (scaled(example, 1000), "D", 92, 21),
    "drifting": (drifting, "D", 92, 21),
    "heavy_tailed": (heavy_tailed, "D", 92, 21),
    "weekly_drifting": (drifting, "7D", 52, 6),
}


def simulate(job):
    scenario, seed = job
    warnings.filterwarnings("ignore")
    logging.disable(logging.CRITICAL)
    import pymc as pm

    from openlift.core import model_pymc
    from openlift.core.pipeline import run_geo_lift_df

    if not getattr(model_pymc.pm, "_quiet", False):
        sample = pm.sample
        pm.sample = lambda **kw: sample(**{**kw, "cores": 1, "progressbar": False})
        pm._quiet = True

    fn, freq, n_pre, n_post = SCENARIOS[scenario]
    rng = np.random.default_rng([seed, list(SCENARIOS).index(scenario)])
    dates = pd.date_range("2024-01-01", periods=n_pre + n_post, freq=freq)
    series = dict(zip(["T", *CONTROLS], fn(rng, len(dates))))
    lift = LIFTS[seed % len(LIFTS)]
    untreated = series["T"][n_pre:].copy()
    series["T"][n_pre:] = untreated * (1 + lift)
    truth = float(untreated.sum() * lift)
    df = pd.concat(
        pd.DataFrame({"date": dates, "geo": g, "outcome": y}) for g, y in series.items()
    )
    day = [d.strftime("%Y-%m-%d") for d in dates]
    m = run_geo_lift_df(
        df, "T", CONTROLS, day[0], day[n_pre - 1], day[n_pre], day[-1], draws=500, tune=500
    )["metrics"]
    lo, hi = m["incremental_outcome_hdi_90"]
    return {
        "scenario": scenario,
        "lift": lift,
        "covered": lo <= truth <= hi,
        "positive": m["p_positive"] >= 0.95,
        "error_pp": 100 * (m["lift_pct_mean"] - lift),
        "width_pct": 100 * (hi - lo) / float(untreated.sum()),
    }


def summarise(rows):
    by = defaultdict(list)
    for r in rows:
        by[r["scenario"]].append(r)
    out = {}
    for name, rs in by.items():
        def rate(key, lift=None):
            v = [r[key] for r in rs if lift is None or r["lift"] == lift]
            return round(float(np.mean(v)), 3) if v else None

        out[name] = {
            "n": len(rs),
            "coverage_90": rate("covered"),
            "false_positive_rate": rate("positive", 0.0),
            "detected_5pct_lift": rate("positive", 0.05),
            "detected_10pct_lift": rate("positive", 0.10),
            "mean_error_pp": rate("error_pp"),
            "mean_interval_width_pct": rate("width_pct"),
        }
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--sims", type=int, default=200, help="simulations per scenario")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--start-seed", type=int, default=0)
    p.add_argument("--scenarios", nargs="+", default=list(SCENARIOS), choices=list(SCENARIOS))
    p.add_argument("--out")
    a = p.parse_args()

    seeds = range(a.start_seed, a.start_seed + a.sims)
    jobs = [(s, i) for i in seeds for s in a.scenarios]
    # Compile once before forking out, so workers share PyTensor's cache
    rows = [simulate(jobs[0])]
    with mp.get_context("spawn").Pool(a.workers) as pool:
        rows += pool.imap_unordered(simulate, jobs[1:])
    text = json.dumps(summarise(rows), indent=2, sort_keys=True)
    print(text)
    if a.out:
        with open(a.out, "w") as f:
            f.write(text + "\n")


if __name__ == "__main__":
    main()
