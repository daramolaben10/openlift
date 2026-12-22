import os
import tempfile
from typing import Optional

_PYTENSOR_CACHE = os.path.join(tempfile.gettempdir(), "openlift_pytensor")
os.makedirs(_PYTENSOR_CACHE, exist_ok=True)
os.environ.setdefault("PYTENSOR_FLAGS", f"base_compiledir={_PYTENSOR_CACHE},compiledir={_PYTENSOR_CACHE}")

import pymc as pm
import numpy as np
import arviz as az

def time_index(step, n_pre: int):
    """Centre the pre-period on 0 with unit length; the post-period continues past 0.5."""
    return (np.asarray(step, dtype=float) - n_pre / 2) / n_pre


def build_model(
    y_pre: np.ndarray,
    X_pre: np.ndarray,
    dow_pre: np.ndarray,
    Z_pre: Optional[np.ndarray] = None
) -> pm.Model:
    """
    Build the PyMC model for the pre-period.

    The outcome is standardised with pre-period statistics, so the priors mean
    the same thing whether the KPI is 10 orders or 10 million in revenue. The
    constants needed to undo this are stored with the trace (``y_loc``,
    ``y_scale``) and ``compute_lift`` reports in original units.

    Residuals follow an AR(1) process and the mean has a linear trend relative
    to the controls. Without these, intervals are far too narrow when a market
    drifts or has multi-day shocks.

    Parameters
    ----------
    y_pre : target geo outcome in pre-period (original units)
    X_pre : control geo features (scaled)
    dow_pre : day-of-week indices
    Z_pre : optional external covariates (holidays, weather)
    """
    T, K = X_pre.shape
    y_pre = np.asarray(y_pre, dtype=float)
    y_loc = float(np.mean(y_pre))
    y_scale = float(np.std(y_pre)) or 1.0
    y = (y_pre - y_loc) / y_scale
    
    with pm.Model() as model:
        pm.Data("y_loc", y_loc)
        pm.Data("y_scale", y_scale)

        # Priors (on the standardised outcome)
        alpha = pm.Normal("alpha", mu=0, sigma=1)
        trend = pm.Normal("trend", mu=0, sigma=0.5)
        beta = pm.Normal("beta", mu=0, sigma=1, shape=K)
        dow_effect = pm.Normal("dow_effect", mu=0, sigma=0.5, shape=7)
        
        sigma = pm.HalfNormal("sigma", sigma=1)
        nu = pm.Deterministic("nu", pm.Exponential("nu_minus_one", lam=1/30) + 1)
        rho = pm.Uniform("rho", lower=-0.2, upper=0.98)
        
        # Expected value
        mu = alpha + pm.math.dot(X_pre, beta) + dow_effect[dow_pre] + trend * time_index(np.arange(T), T)
        
        # External covariates (holidays, weather)
        if Z_pre is not None and Z_pre.shape[1] > 0:
            n_cov = Z_pre.shape[1]
            gamma = pm.Normal("gamma", mu=0, sigma=0.5, shape=n_cov)
            mu = mu + pm.math.dot(Z_pre, gamma)
        
        # Likelihood: each point is conditioned on the previous residual. The
        # first point has none, so it uses the AR(1) stationary scale.
        cond_mu = pm.math.concatenate([mu[:1], mu[1:] + rho * (y[:-1] - mu[:-1])])
        cond_sigma = pm.math.concatenate([
            (sigma / pm.math.sqrt(1 - rho**2)).reshape((1,)),
            sigma * np.ones(T - 1),
        ])
        _y_obs = pm.StudentT("y_obs", nu=nu, mu=cond_mu, sigma=cond_sigma, observed=y)
        
    return model

def fit_model(
    model: pm.Model, 
    draws: int = 1000, 
    tune: int = 1000, 
    chains: int = 2, 
    target_accept: float = 0.9,
    random_seed: int = 42
) -> az.InferenceData:
    """
    Sample from the model.
    """
    _ensure_writable_pytensor_cache()
    with model:
        idata = pm.sample(
            draws=draws, 
            tune=tune, 
            chains=chains, 
            target_accept=target_accept,
            random_seed=random_seed,
            progressbar=True
        )
    return idata


def _ensure_writable_pytensor_cache() -> None:
    """
    PyTensor defaults to ~/.pytensor, which is not always writable in managed
    runtimes. Point it at /tmp unless the caller has configured a usable cache.
    """
    try:
        import pytensor

        current = os.path.expanduser(str(pytensor.config.compiledir))
        if os.access(current, os.R_OK | os.W_OK | os.X_OK):
            return
        fallback = os.path.join(tempfile.gettempdir(), "openlift_pytensor")
        os.makedirs(fallback, exist_ok=True)
        pytensor.config.compiledir = fallback
    except Exception:
        fallback = os.path.join(tempfile.gettempdir(), "openlift_pytensor")
        os.makedirs(fallback, exist_ok=True)
        os.environ.setdefault("PYTENSOR_FLAGS", f"compiledir={fallback}")
