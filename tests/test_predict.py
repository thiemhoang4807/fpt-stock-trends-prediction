import json
from pathlib import Path
import sys

import joblib
import pandas as pd
import pytest
from sklearn.linear_model import Ridge

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from features import RESEARCH_END_DATE, load_price_data
from fetch_supplemental import MODEL_SUPPLEMENTAL_COLUMNS
from predict import DEFAULT_INPUT, PRICE_BASIS, predict_latest


@pytest.fixture
def forecast_files(tmp_path):
    prices = load_price_data(DEFAULT_INPUT)
    input_path = tmp_path / "prices.csv"
    output_path = tmp_path / "forecast.json"
    calendar_path = tmp_path / "hose.csv"
    pd.DataFrame({"date": ["2025-09-30", "2025-10-01", "2025-10-02", "2025-10-03"]}).to_csv(
        calendar_path, index=False
    )
    model = Ridge().fit(pd.DataFrame({"current_close": [80.0, 90.0]}), [0.001, 0.003])
    joblib.dump(
        {
            "model": model,
            "model_name": "Ridge",
            "feature_columns": ["current_close"],
            "trained_through_target_date": RESEARCH_END_DATE,
        },
        tmp_path / "best_regressor.joblib",
    )
    return prices, input_path, output_path, calendar_path


def with_october_bar(prices):
    row = pd.DataFrame({
        "time": [pd.Timestamp("2025-10-01")],
        "open": [83.3], "high": [84.0], "low": [82.0], "close": [83.5],
        "volume": [7405100],
    })
    return pd.concat([prices, row], ignore_index=True)


def test_snapshot_and_declared_extension_predict_distinct_target_sessions(tmp_path, forecast_files):
    prices, source, output, calendar = forecast_files
    snapshot = predict_latest(DEFAULT_INPUT, tmp_path, output)
    assert snapshot["as_of_session"] == "2025-09-30"
    assert snapshot["target_session"] == "2025-10-01"
    assert snapshot["current_close"] == 82.54
    assert snapshot["price_basis"] == PRICE_BASIS

    with_october_bar(prices).to_csv(source, index=False)
    with pytest.raises(ValueError, match="Last input session is 2025-10-01"):
        predict_latest(source, tmp_path, output)
    with pytest.raises(ValueError, match="requires --price-basis"):
        predict_latest(source, tmp_path, output, as_of="2025-10-01")
    with pytest.raises(ValueError, match="requires --calendar"):
        predict_latest(source, tmp_path, output, as_of="2025-10-01", price_basis=PRICE_BASIS)
    extended = predict_latest(
        source, tmp_path, output, as_of="2025-10-01", calendar_path=calendar, price_basis=PRICE_BASIS
    )
    assert extended == json.loads(output.read_text(encoding="utf-8"))
    assert extended["as_of_session"] == "2025-10-01"
    assert extended["target_session"] == "2025-10-02"
    assert extended["target_calendar"] == "declared_hose_calendar"
    assert extended["current_close"] == 83.5
    assert extended["predicted_next_close"] != snapshot["predicted_next_close"]


def test_ridge_refuses_origin_before_fitted_target_cutoff(tmp_path, forecast_files):
    prices, source, output, _ = forecast_files
    prices.iloc[:-1].to_csv(source, index=False)
    with pytest.raises(ValueError, match="predates the fitted target cutoff 2025-09-30"):
        predict_latest(source, tmp_path, output, as_of="2025-09-29")


def test_mismatched_training_snapshot_is_rejected(tmp_path, forecast_files):
    _, _, output, _ = forecast_files
    path = tmp_path / "best_regressor.joblib"
    artifact = joblib.load(path)
    artifact["price_snapshot_sha256"] = "0" * 64
    joblib.dump(artifact, path)
    with pytest.raises(ValueError, match="trained with a different OHLCV snapshot"):
        predict_latest(DEFAULT_INPUT, tmp_path, output)


def test_invalid_ohlc_units_gaps_and_warmup_are_rejected(tmp_path, forecast_files):
    prices, source, output, calendar = forecast_files
    prices.iloc[-30:].to_csv(source, index=False)
    with pytest.raises(ValueError, match="At least 50 observed sessions"):
        predict_latest(source, tmp_path, output)

    prices.drop(prices.index[-3]).to_csv(source, index=False)
    with pytest.raises(ValueError, match="must preserve all verified snapshot sessions"):
        predict_latest(source, tmp_path, output)

    output_units = ["open", "high", "low", "close"]
    in_vnd = prices.copy()
    in_vnd[output_units] = in_vnd[output_units] * 1000
    in_vnd.to_csv(source, index=False)
    with pytest.raises(ValueError, match="verified snapshot values or adjusted-thousand-VND basis"):
        predict_latest(source, tmp_path, output)

    extension = with_october_bar(prices)
    extension.loc[extension.index[-1], output_units] *= 1000
    extension.to_csv(source, index=False)
    with pytest.raises(ValueError, match="scale jump"):
        predict_latest(
            source, tmp_path, output, as_of="2025-10-01", calendar_path=calendar, price_basis=PRICE_BASIS
        )

    prices.loc[prices.index[-1], "high"] = 80.0
    prices.to_csv(source, index=False)
    with pytest.raises(ValueError, match="Invalid OHLC envelope on 2025-09-30"):
        predict_latest(source, tmp_path, output)


def test_declared_hose_calendar_rejects_missing_extension_bar(tmp_path, forecast_files):
    prices, source, output, calendar = forecast_files
    extension = with_october_bar(prices)
    extension.loc[extension.index[-1], "time"] = pd.Timestamp("2025-10-02")
    extension.to_csv(source, index=False)
    with pytest.raises(ValueError, match="must match all declared HOSE sessions"):
        predict_latest(
            source, tmp_path, output, as_of="2025-10-02", calendar_path=calendar, price_basis=PRICE_BASIS
        )


def test_latest_supplemental_missing_value_is_rejected(tmp_path, forecast_files):
    prices, _, output, _ = forecast_files
    dates = prices["time"].iloc[-2:].reset_index(drop=True)
    supplement = pd.DataFrame({"date": dates})
    for column in MODEL_SUPPLEMENTAL_COLUMNS:
        supplement[column] = 1.0
    supplement.loc[1, "usd_vnd_rate"] = float("nan")
    supplement_path = tmp_path / "supplement.csv"
    supplement.to_csv(supplement_path, index=False)
    model = Ridge().fit(pd.DataFrame({"usd_vnd_rate": [1.0, 2.0]}), [0.001, 0.003])
    joblib.dump(
        {
            "model": model,
            "model_name": "Ridge",
            "feature_columns": ["usd_vnd_rate"],
            "trained_through_target_date": RESEARCH_END_DATE,
        },
        tmp_path / "best_regressor.joblib",
    )
    with pytest.raises(ValueError, match="Latest session is missing.*usd_vnd_rate"):
        predict_latest(DEFAULT_INPUT, tmp_path, output, supplement_path)

    supplement.loc[1, "usd_vnd_rate"] = 1.0
    supplement.to_csv(supplement_path, index=False)
    result = predict_latest(DEFAULT_INPUT, tmp_path, output, supplement_path)
    assert result["predicted_next_log_return"] == pytest.approx(model.predict(supplement.iloc[[-1]][["usd_vnd_rate"]])[0])
