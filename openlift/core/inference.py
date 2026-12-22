import arviz as az
import numpy as np
from typing import Dict, Any, List, Optional

from .model_pymc import time_index


def compute_lift(
    idata: az.InferenceData,
    y_post: np.ndarray,
    X_post: np.ndarray,
    dow_post: np.ndarray,
    y_pre: np.ndarray,
    X_pre: np.ndarray,
    dow_pre: np.ndarray,
    Z_post: Optional[np.ndarray] = None,
    covariate_names: Optional[List[str]] = None,
    Z_pre: Optional[np.ndarray] = None,
    steps_ahead: Optional[np.ndarray] = None,
    random_seed: int = 42,
) -> Dict[str, Any]:
    """
    Draw the posterior predictive counterfactual for the post-period and
    calculate lift metrics in original outcome units.

    Each draw includes observation noise as well as parameter uncertainty:
    we compare against one untreated path that could have happened, not
    against its average.
    
    Parameters
    ----------
    y_pre, X_pre, dow_pre, Z_pre : pre-period inputs the model was fitted on,
        needed to carry the final residual forward
    steps_ahead : time steps from the last pre-period point to each post-period
        point. Defaults to 1..T; pass it when there is a gap before treatment.
    Z_post : optional covariate matrix for the post-period  
    covariate_names : optional list of names for each covariate column
    """
    posterior = idata.posterior
    
    alpha_samples = posterior["alpha"].values  # (C, D)
    beta_samples = posterior["beta"].values    # (C, D, K)
    dow_effect_samples = posterior["dow_effect"].values # (C, D, 7)
    
    n_samples = alpha_samples.size
    alpha_flat = alpha_samples.reshape(n_samples) 
    beta_flat = beta_samples.reshape(n_samples, -1) 
    dow_effect_flat = dow_effect_samples.reshape(n_samples, -1) 
    
    y_loc = float(idata.constant_data["y_loc"])
    y_scale = float(idata.constant_data["y_scale"])
    trend_flat = posterior["trend"].values.reshape(n_samples)
    sigma_flat = posterior["sigma"].values.reshape(n_samples)
    nu_flat = posterior["nu"].values.reshape(n_samples)
    rho_flat = posterior["rho"].values.reshape(n_samples)

    n_pre = len(y_pre)
    if steps_ahead is None:
        steps_ahead = np.arange(1, len(y_post) + 1)
    steps_ahead = np.asarray(steps_ahead, dtype=int)

    term1 = alpha_flat[:, np.newaxis]
    term2 = np.dot(X_post, beta_flat.T).T
    term3 = dow_effect_flat[:, dow_post]
    
    term5 = np.outer(trend_flat, time_index(n_pre - 1 + steps_ahead, n_pre))
    
    y_hat_samples = term1 + term2 + term3 + term5

    # Fitted value at the last pre-period point, to get its residual
    last_fit = (
        alpha_flat
        + beta_flat @ X_pre[-1]
        + dow_effect_flat[:, dow_pre[-1]]
        + trend_flat * time_index(n_pre - 1, n_pre)
    )
    
    # Add covariate term if present
    covariate_effects = {}
    if Z_post is not None and "gamma" in posterior:
        gamma_samples = posterior["gamma"].values  # (C, D, n_cov)
        gamma_flat = gamma_samples.reshape(n_samples, -1)
        term4 = np.dot(Z_post, gamma_flat.T).T
        y_hat_samples = y_hat_samples + term4
        last_fit = last_fit + gamma_flat @ Z_pre[-1]
        
        # Report per-covariate effect sizes
        gamma_means = np.mean(gamma_flat, axis=0) * y_scale
        names = covariate_names if covariate_names else [f"cov_{i}" for i in range(len(gamma_means))]
        for i, name in enumerate(names):
            covariate_effects[name] = float(gamma_means[i])
    
    # Simulate AR(1) residual paths forward from the last pre-period residual
    rng = np.random.default_rng(random_seed)
    horizon = int(steps_ahead.max())
    shocks = rng.standard_t(nu_flat[:, np.newaxis], size=(n_samples, horizon))
    shocks *= sigma_flat[:, np.newaxis]
    residual = (y_pre[-1] - y_loc) / y_scale - last_fit
    paths = np.empty((n_samples, horizon))
    for h in range(horizon):
        residual = rho_flat * residual + shocks[:, h]
        paths[:, h] = residual

    y_hat_samples = (y_hat_samples + paths[:, steps_ahead - 1]) * y_scale + y_loc

    y_post_total = np.sum(y_post)
    y_hat_total_samples = np.sum(y_hat_samples, axis=1)
    
    lift_samples = y_post_total - y_hat_total_samples
    lift_pct_samples = lift_samples / y_hat_total_samples
    
    metrics = {}
    metrics["observed_outcome_sum"] = float(y_post_total)
    metrics["predicted_outcome_mean"] = float(np.mean(y_hat_total_samples))
    metrics["incremental_outcome_mean"] = float(np.mean(lift_samples))
    metrics["incremental_outcome_hdi_90"] = [float(x) for x in az.hdi(lift_samples, hdi_prob=0.9)]
    metrics["lift_pct_mean"] = float(np.mean(lift_pct_samples))
    metrics["lift_pct_hdi_90"] = [float(x) for x in az.hdi(lift_pct_samples, hdi_prob=0.9)]
    metrics["p_positive"] = float(np.mean(lift_samples > 0))
    metrics["model_intercept"] = float(np.mean(alpha_flat) * y_scale + y_loc)
    metrics["model_coefficients"] = [float(x) for x in np.mean(beta_flat, axis=0) * y_scale]
    metrics["dow_effect"] = [float(x) for x in np.mean(dow_effect_flat, axis=0) * y_scale]
    hist_counts, hist_edges = np.histogram(lift_samples, bins=20)
    metrics["posterior_lift_distribution"] = {
        "samples_preview": [float(x) for x in lift_samples[:200]],
        "histogram_counts": [int(x) for x in hist_counts],
        "histogram_edges": [float(x) for x in hist_edges],
        "quantiles": {
            "p05": float(np.quantile(lift_samples, 0.05)),
            "p25": float(np.quantile(lift_samples, 0.25)),
            "p50": float(np.quantile(lift_samples, 0.50)),
            "p75": float(np.quantile(lift_samples, 0.75)),
            "p95": float(np.quantile(lift_samples, 0.95)),
        },
    }
    
    low, high = np.quantile(y_hat_samples, [0.05, 0.95], axis=0)
    metrics["expected_without_campaign"] = {
        "mean": [float(x) for x in y_hat_samples.mean(axis=0)],
        "low_90": [float(x) for x in low],
        "high_90": [float(x) for x in high],
    }

    if covariate_effects:
        metrics["covariate_effects"] = covariate_effects
    
    return metrics


def compare_cells(
    cell_a_result: Dict[str, Any],
    cell_b_result: Dict[str, Any],
    label_a: str = "Cell A",
    label_b: str = "Cell B",
) -> Dict[str, Any]:
    """
    Compare two experiment cells using their lift metrics.

    Uses the incremental lift values and confidence intervals to compute
    the probability that one cell outperforms the other.

    Parameters
    ----------
    cell_a_result, cell_b_result : dicts returned by _run_pipeline
    label_a, label_b : human-readable labels

    Returns
    -------
    Dict with comparison metrics.
    """
    try:
        a_metrics = cell_a_result["metrics"]
        b_metrics = cell_b_result["metrics"]

        a_lift = a_metrics["incremental_outcome_mean"]
        b_lift = b_metrics["incremental_outcome_mean"]

        a_lift_pct = a_metrics["lift_pct_mean"]
        b_lift_pct = b_metrics["lift_pct_mean"]

        a_confidence = a_metrics["p_positive"]
        b_confidence = b_metrics["p_positive"]

        # Use HDI to estimate uncertainty overlap
        a_hdi = a_metrics.get("incremental_outcome_hdi_90", [0, 0])
        b_hdi = b_metrics.get("incremental_outcome_hdi_90", [0, 0])

        # Approximate P(A > B) using a Normal approximation
        # from the mean and HDI width
        a_std = (a_hdi[1] - a_hdi[0]) / (2 * 1.645)  # 90% HDI ≈ ±1.645σ
        b_std = (b_hdi[1] - b_hdi[0]) / (2 * 1.645)

        # P(A > B) where A ~ N(μ_a, σ_a²), B ~ N(μ_b, σ_b²)
        # A - B ~ N(μ_a - μ_b, σ_a² + σ_b²)
        diff_mean = a_lift - b_lift
        diff_std = np.sqrt(a_std**2 + b_std**2)

        if diff_std > 0:
            from scipy.stats import norm
            p_a_greater = float(norm.cdf(diff_mean / diff_std))
        else:
            p_a_greater = 1.0 if diff_mean > 0 else 0.0

        # Determine winner
        if p_a_greater > 0.9:
            winner = label_a
            confidence_level = "high"
        elif p_a_greater < 0.1:
            winner = label_b
            confidence_level = "high"
        elif p_a_greater > 0.7:
            winner = label_a
            confidence_level = "moderate"
        elif p_a_greater < 0.3:
            winner = label_b
            confidence_level = "moderate"
        else:
            winner = "Inconclusive"
            confidence_level = "low"

        return {
            f"{label_a}_lift": a_lift,
            f"{label_b}_lift": b_lift,
            f"{label_a}_lift_pct": a_lift_pct,
            f"{label_b}_lift_pct": b_lift_pct,
            f"p_{label_a}_greater": p_a_greater,
            f"p_{label_b}_greater": 1.0 - p_a_greater,
            "absolute_delta": abs(a_lift - b_lift),
            "winner": winner,
            "confidence_level": confidence_level,
        }

    except Exception as e:
        return {"error": f"Comparison failed: {e}"}
