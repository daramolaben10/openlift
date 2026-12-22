import logging
import pandas as pd
import numpy as np
from typing import Tuple, List, Optional

logger = logging.getLogger(__name__)

class StandardScaler:
    def __init__(self):
        self.mean = None
        self.std = None
        
    def fit(self, X: np.ndarray):
        self.mean = np.mean(X, axis=0)
        self.std = np.std(X, axis=0)
        # Avoid division by zero if std is zero (constant feature)
        self.std[self.std == 0] = 1.0
        
    def transform(self, X: np.ndarray) -> np.ndarray:
        if self.mean is None or self.std is None:
            raise ValueError("Scaler not fitted")
        return (X - self.mean) / self.std

MIN_WEEKLY_PRE_POINTS = 8


def infer_step_days(index: pd.DatetimeIndex) -> int:
    """Return 7 if every gap between dates is a whole number of weeks, else 1."""
    gaps = pd.DatetimeIndex(index).unique().sort_values().to_series().diff().dropna().dt.days
    return 7 if len(gaps) and (gaps % 7 == 0).all() else 1


def period_index(
    index: pd.DatetimeIndex, start: pd.Timestamp, end: pd.Timestamp, step_days: int
) -> pd.DatetimeIndex:
    """Every date expected between start and end, on the data's own weekly grid if weekly."""
    if step_days == 1:
        return pd.date_range(start=start, end=end, freq="D")
    offset = (index.min() - start).days % step_days
    return pd.date_range(start=start + pd.Timedelta(days=offset), end=end, freq=f"{step_days}D")


def make_features(
    df_wide: pd.DataFrame, 
    test_geo: str, 
    control_geos: List[str], 
    pre_start: pd.Timestamp, 
    pre_end: pd.Timestamp, 
    post_start: pd.Timestamp, 
    post_end: pd.Timestamp,
    country_code: Optional[str] = None,
    latitude: Optional[float] = None,
    longitude: Optional[float] = None,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, "StandardScaler", Optional[np.ndarray], Optional[np.ndarray], List[str]]:
    """
    Prepare features for modeling.
    
    Returns
    -------
    y_pre, X_pre, dow_pre, y_post, X_post, dow_post, scaler,
    Z_pre (optional covariates), Z_post (optional covariates),
    covariate_names (list of covariate column names)
    """
    # Filter by date range
    step_days = infer_step_days(df_wide.index)
    expected_pre_idx = period_index(df_wide.index, pre_start, pre_end, step_days)
    expected_post_idx = period_index(df_wide.index, post_start, post_end, step_days)
    if step_days == 7:
        if len(expected_pre_idx) < MIN_WEEKLY_PRE_POINTS:
            raise ValueError(
                f"Weekly data needs at least {MIN_WEEKLY_PRE_POINTS} pre-period weeks; "
                f"found {len(expected_pre_idx)}."
            )
        if country_code or (latitude is not None and longitude is not None):
            raise ValueError("Holiday and weather covariates need daily data; this data is weekly.")
    if len(expected_post_idx) == 0:
        raise ValueError("No data points fall inside the post-period.")
    
    try:
        # Reindex to the data's own frequency. This introduces NaNs for missing dates.
        pre_df = df_wide.reindex(expected_pre_idx)
        post_df = df_wide.reindex(expected_post_idx)
        
        # Missing dates are treated as 0 (e.g. no conversions on that day).
        pre_nan = int(pre_df.isna().sum().sum())
        post_nan = int(post_df.isna().sum().sum())
        if pre_nan or post_nan:
            logger.warning(
                "Imputed %d missing values with 0 in the pre-period and %d in the "
                "post-period. If gaps are due to data quality issues rather than "
                "genuine zero-activity days, results may be distorted.",
                pre_nan,
                post_nan,
            )
        pre_df = pre_df.fillna(0)
        post_df = post_df.fillna(0)
        
    except Exception as e:
        raise ValueError(f"Error reindexing dates: {e}")
        
    # Validation removed as we now explicitly handle missing data as 0.

    # Extract Y (test geo)
    y_pre = pre_df[test_geo].values
    y_post = post_df[test_geo].values
    
    # Extract X (control geos)
    X_pre_raw = pre_df[control_geos].values
    X_post_raw = post_df[control_geos].values
    
    # Scale X
    scaler = StandardScaler()
    scaler.fit(X_pre_raw)
    X_pre = scaler.transform(X_pre_raw)
    X_post = scaler.transform(X_post_raw)
    
    # DoW features (0=Monday, 6=Sunday)
    dow_pre = pre_df.index.dayofweek.values
    dow_post = post_df.index.dayofweek.values
    
    # --- External Covariates ---
    Z_pre = None
    Z_post = None
    covariate_names = []
    
    if country_code or (latitude is not None and longitude is not None):
        from .covariates import build_covariates
        
        # Build for full range (pre + post)
        full_idx = expected_pre_idx.append(expected_post_idx)
        
        result = build_covariates(
            date_index=full_idx,
            country_code=country_code,
            latitude=latitude,
            longitude=longitude,
            geo_name=test_geo,
        )
        
        if result is not None:
            Z_full, covariate_names = result
            n_pre = len(expected_pre_idx)
            Z_pre = Z_full[:n_pre]
            Z_post = Z_full[n_pre:]
    
    return y_pre, X_pre, dow_pre, y_post, X_post, dow_post, scaler, Z_pre, Z_post, covariate_names
