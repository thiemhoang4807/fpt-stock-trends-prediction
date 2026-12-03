"""Robust, close-anchored price forecasts with a damped log-return correction."""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.linear_model import HuberRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from fetch_supplemental import MARKET_COLUMNS, load_market_closes
from sequence_models import _validate_indices


REFINEMENT_SETTINGS = {
    "alpha": 50.0,
    "epsilon": 1.15,
    "max_iter": 500,
    "target_scale": 100.0,
    "correction_scale": 0.25,
    "sample_weighting": "current close divided by mean current close of the fit rows",
}


def _market_features(dates: pd.Series, market_closes: pd.DataFrame | None) -> pd.DataFrame:
    """Compute trailing market features keyed to exactly the forecast-origin date."""
    source = load_market_closes() if market_closes is None else market_closes
    times = pd.to_datetime(source["time"], errors="raise").dt.normalize()
    close = pd.Series(source["close"].to_numpy(dtype=float), index=times)
    if close.index.hasnans or not close.index.is_unique:
        raise ValueError("VN-Index close dates must be present and unique")
    close = close.sort_index().loc[: dates.max()]
    if not np.isfinite(close.to_numpy()).all() or close.le(0).any():
        raise ValueError("VN-Index closes must be positive and finite")
    log_return = np.log(close).diff()
    market = pd.DataFrame(
        {
            "vnindex_return_1d": log_return,
            "vnindex_volatility_20d": log_return.rolling(20).std(ddof=0),
        }
    ).reindex(pd.DatetimeIndex(dates))
    if market.isna().any(axis=None):
        raise ValueError("Missing same-session VN-Index close or its trailing context")
    return market.set_axis(dates.index)


def _refinement_features(
    table: pd.DataFrame,
    columns: list[str],
    market_closes: pd.DataFrame | None,
) -> pd.DataFrame:
    """Maintain the input list while changing the representation of price levels."""
    features = table.loc[:, columns].astype(float).copy()
    close = table["current_close"].astype(float)
    price_columns = [
        col for col in ("current_open", "current_high", "current_low") if col in columns
    ]
    if close.le(0).any() or features[price_columns].le(0).any(axis=None):
        raise ValueError("Prices must be positive before log transformation")
    features[price_columns] = np.log(features[price_columns].div(close, axis=0))
    if "current_close" in columns:
        features["current_close"] = np.log(close)
    if "current_volume" in columns:
        if features["current_volume"].lt(0).any():
            raise ValueError("Volume must be nonnegative before log transformation")
        features["current_volume"] = np.log1p(features["current_volume"])
    market_columns = [column for column in MARKET_COLUMNS if column in columns]
    if market_columns and len(table):
        dates = pd.to_datetime(table["date"], errors="raise").dt.normalize()
        if dates.isna().any():
            raise ValueError("Forecast-origin dates cannot be missing")
        market = _market_features(dates, market_closes)
        features[market_columns] = market[market_columns].to_numpy()
    if not np.isfinite(features.to_numpy()).all():
        raise ValueError("Robust price inputs must be finite")
    return features


def fit_refinement(
    data: pd.DataFrame,
    columns: list[str],
    train_indices,
    evaluation_indices,
    *,
    market_closes: pd.DataFrame | None = None,
) -> tuple[np.ndarray, dict]:
    """Train a Huber correction and return held-out forecasts in log-return units."""
    train_indices, evaluation_indices = _validate_indices(
        data, train_indices, evaluation_indices
    )
    train = data.iloc[train_indices]
    evaluation = data.iloc[evaluation_indices]
    model = make_pipeline(
        StandardScaler(),
        HuberRegressor(
            alpha=REFINEMENT_SETTINGS["alpha"],
            epsilon=REFINEMENT_SETTINGS["epsilon"],
            max_iter=REFINEMENT_SETTINGS["max_iter"],
        ),
    )
    close = train["current_close"].to_numpy(dtype=float)
    model.fit(
        _refinement_features(train, columns, market_closes),
        train["next_log_return"].to_numpy(dtype=float) * REFINEMENT_SETTINGS["target_scale"],
        huberregressor__sample_weight=close / close.mean(),
    )
    artifact = {
        "model_kind": "robust_price",
        "task": "regression",
        "model": model,
        "feature_columns": list(columns),
        "target_scale": REFINEMENT_SETTINGS["target_scale"],
        "correction_scale": REFINEMENT_SETTINGS["correction_scale"],
        "market_timing": (
            "same_session_after_close" if set(columns).intersection(MARKET_COLUMNS) else None
        ),
    }
    return predict_refinement(artifact, evaluation, market_closes=market_closes), artifact


def predict_refinement(
    artifact: dict, table: pd.DataFrame, *, market_closes: pd.DataFrame | None = None
) -> np.ndarray:
    """Apply the fitted correction to rows whose session has already closed."""
    if table.empty:
        return np.array([], dtype=float)
    features = _refinement_features(table, artifact["feature_columns"], market_closes)
    return artifact["model"].predict(features) * (
        artifact["correction_scale"] / artifact["target_scale"]
    )
