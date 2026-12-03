from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fetch_supplemental import MARKET_COLUMNS
from price_refinement import _market_features, fit_refinement, predict_refinement


def test_market_features_use_exact_origin_close_and_trailing_sessions():
    dates = pd.bdate_range("2023-01-01", periods=32)
    closes = 300.0 + np.arange(len(dates)) ** 1.3
    market = pd.DataFrame({"time": dates, "close": closes})
    origin = pd.Series([dates[-3]], index=[73])
    features = _market_features(origin, market)
    expected_returns = np.diff(np.log(closes[:-2]))
    assert features.loc[73, "vnindex_return_1d"] == pytest.approx(expected_returns[-1])
    assert features.loc[73, "vnindex_volatility_20d"] == pytest.approx(
        expected_returns[-20:].std(ddof=0)
    )
    edited_future = market.copy()
    edited_future.loc[edited_future.time.gt(origin.iloc[0]), "close"] *= 30
    pd.testing.assert_frame_equal(features, _market_features(origin, edited_future))
    with pytest.raises(ValueError, match="Missing same-session"):
        _market_features(origin, market.loc[market.time.ne(origin.iloc[0])])


def test_refinement_scaler_parameters_use_only_training_rows():
    dates = pd.bdate_range("2023-01-01", periods=60)
    market = pd.DataFrame({"time": dates, "close": 300.0 + np.arange(len(dates)) ** 1.3})
    closing = 70 + np.sin(np.arange(40) / 3)
    frame = pd.DataFrame(
        {
            "date": dates[20:],
            "current_close": closing,
            "current_open": closing - 0.5,
            "current_volume": np.arange(40) + 100.0,
            "next_log_return": np.cos(np.arange(40)) / 100,
            "vnindex_return_1d": 0.0,
            "vnindex_volatility_20d": 0.0,
        }
    )
    columns = ["current_close", "current_open", "current_volume", *MARKET_COLUMNS]
    train = np.arange(30)
    holdout = np.arange(30, 40)
    forecasts, artifact = fit_refinement(frame, columns, train, holdout, market_closes=market)
    changed = frame.copy()
    changed.loc[holdout, "next_log_return"] *= 20
    changed.loc[holdout, "current_volume"] *= 20
    _, repeated = fit_refinement(changed, columns, train, holdout, market_closes=market)
    assert forecasts.shape == (len(holdout),)
    scaler = artifact["model"].named_steps["standardscaler"]
    assert scaler.n_samples_seen_ == len(train)
    assert scaler.mean_[0] == pytest.approx(np.log(closing[:30]).mean())
    np.testing.assert_array_equal(
        scaler.mean_, repeated["model"].named_steps["standardscaler"].mean_
    )
    np.testing.assert_array_equal(
        artifact["model"].named_steps["huberregressor"].coef_,
        repeated["model"].named_steps["huberregressor"].coef_,
    )
    np.testing.assert_allclose(
        forecasts, predict_refinement(artifact, frame.iloc[holdout], market_closes=market)
    )
