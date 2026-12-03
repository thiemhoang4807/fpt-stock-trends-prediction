"""Evaluate next-session closing prices and their internal log-return forecasts."""

import numpy as np
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score


def restore_price(current_close, predicted_log_return):
    close = np.asarray(current_close, dtype=float)
    returns = np.asarray(predicted_log_return, dtype=float)
    if not np.isfinite(close).all() or (close <= 0).any():
        raise ValueError("Current close must be finite and positive")
    if not np.isfinite(returns).all():
        raise ValueError("Forecast log returns must be finite")
    with np.errstate(over="raise", invalid="raise"):
        result = close * np.exp(returns)
    if not np.isfinite(result).all() or (result <= 0).any():
        raise ValueError("Restored prices must be finite and positive")
    return result


def price_metrics(actual, predicted, current_close):
    actual, predicted, current = [
        np.asarray(x, dtype=float) for x in (actual, predicted, current_close)
    ]
    if not (actual.shape == predicted.shape == current.shape) or not actual.size:
        raise ValueError("Nonempty arrays must have matching shapes")
    if not np.isfinite([actual, predicted, current]).all() or any(
        (prices <= 0).any() for prices in (actual, predicted, current)
    ):
        raise ValueError("Invalid metric inputs")
    relative_error = np.abs(predicted - actual) / actual
    mae = float(mean_absolute_error(actual, predicted))
    baseline_mae = float(mean_absolute_error(actual, current))
    result = {
        "mae": mae,
        "rmse": float(np.sqrt(mean_squared_error(actual, predicted))),
        "r2": float(r2_score(actual, predicted)) if actual.size >= 2 else np.nan,
        "mape_percent": float(relative_error.mean() * 100),
        "baseline_mae": baseline_mae,
        "mae_skill_percent": (1 - mae / baseline_mae) * 100 if baseline_mae else np.nan,
    }
    for label, tolerance in [("0_5", 0.005), ("1", 0.01), ("2", 0.02)]:
        result[f"tolerance_accuracy_{label}_percent"] = float(
            (relative_error <= tolerance).mean() * 100
        )
    return result


def evaluate_returns(frame, predicted):
    predicted = np.asarray(predicted, dtype=float)
    if predicted.shape != (len(frame),):
        raise ValueError("One forecast is required for each evaluation row")
    prices = restore_price(frame.current_close, predicted)
    result = price_metrics(frame.next_close, prices, frame.current_close)
    actual = frame.next_log_return.to_numpy(dtype=float)
    result.update(
        log_return_mae=float(mean_absolute_error(actual, predicted)),
        log_return_rmse=float(np.sqrt(mean_squared_error(actual, predicted))),
        evaluation_rows=len(frame),
    )
    return result
