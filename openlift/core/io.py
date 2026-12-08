from typing import Sequence

import pandas as pd


def load_data(
    path: str, 
    date_col: str, 
    geo_col: str, 
    outcome_col: str
) -> pd.DataFrame:
    """
    Load data from CSV, validate, and pivot to wide format.
    
    Returns:
        pd.DataFrame: A wide dataframe with dates as index and geos as columns.
    """
    df = load_long_data(path, date_col, geo_col, outcome_col)
    return pivot_outcomes(df, date_col, geo_col, outcome_col)


def load_long_data(path: str, date_col: str, geo_col: str, outcome_col: str) -> pd.DataFrame:
    """Read and validate the long-form CSV without pivoting it."""
    try:
        df = pd.read_csv(path)
    except FileNotFoundError:
        raise FileNotFoundError(f"Data file not found at {path}")
    
    # Check columns
    missing_cols = [c for c in [date_col, geo_col, outcome_col] if c not in df.columns]
    if missing_cols:
        raise ValueError(f"Missing columns in data: {missing_cols}")
        
    # Parse dates
    try:
        df[date_col] = pd.to_datetime(df[date_col])
    except Exception as e:
        raise ValueError(f"Could not parse date column '{date_col}': {e}")
        
    return df


def pivot_outcomes(
    df: pd.DataFrame, date_col: str, geo_col: str, outcome_col: str
) -> pd.DataFrame:
    """Sum duplicate records without turning an all-null outcome into zero."""
    totals = df.groupby([date_col, geo_col])[outcome_col].sum(min_count=1)
    return totals.unstack(geo_col).sort_index()


def require_daily_outcomes(
    df_wide: pd.DataFrame,
    dates: pd.DatetimeIndex,
    geos: Sequence[str],
    context: str,
) -> pd.DataFrame:
    """Return the requested daily panel, or report unavailable geo-days."""
    if dates.empty:
        raise ValueError(f"{context}: no daily observations in the requested window.")

    panel = df_wide.reindex(index=dates, columns=list(geos))
    missing = panel.isna()
    count = int(missing.sum().sum())
    if count:
        examples = []
        for day, row in missing.loc[missing.any(axis=1)].iterrows():
            for geo, absent in row.items():
                if absent:
                    examples.append(f"{day.date()} ({geo})")
                    if len(examples) == 5:
                        break
            if len(examples) == 5:
                break
        raise ValueError(
            f"{context} requires daily data: {count} missing geo-day outcome(s), "
            f"including {', '.join(examples)}. Weekly data are not supported. "
            "Use 0 only for a confirmed zero outcome."
        )
    return panel
