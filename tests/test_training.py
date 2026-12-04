"""Leakage, price metric, selection and saved forecast consistency checks."""

from pathlib import Path
import sys
import json
import joblib
import numpy as np
import pandas as pd
import pytest
from sklearn.linear_model import Ridge

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
import train
from features import build_feature_table
from fetch_supplemental import MODEL_SUPPLEMENTAL_COLUMNS
from predict import predict_latest
from metrics import evaluate_returns, price_metrics, restore_price
from prepare import feature_groups


def test_fold_scaler_does_not_learn_from_validation():
    frame = pd.DataFrame(
        {
            "x": np.r_[np.arange(80), np.arange(20) + 10000.0],
            "next_log_return": np.sin(np.arange(100)) * 0.01,
        }
    )
    _, artifact = train.fit_candidate(
        dict(kind="ridge", alpha=10), frame, ["x"], np.arange(80), np.arange(81, 100)
    )
    scaler = artifact["model"].named_steps["standardscaler"]
    assert scaler.n_samples_seen_ == 80
    assert scaler.mean_[0] == pytest.approx(39.5)


def test_five_folds_have_purge_and_never_use_holdout():
    for a, b in train.cv_splits(850):
        assert a.max() + 1 < b.min()
        assert b.max() < 850
    assert len(train.cv_splits(850)) == 5


def test_price_scores_match_definitions_after_return_conversion():
    frame = pd.DataFrame(
        dict(
            current_close=[100, 100, 100],
            next_close=[110, 90, 100],
            next_log_return=np.log([1.1, 0.9, 1]),
        )
    )
    result = evaluate_returns(frame, np.log([1.05, 0.95, 1.02]))
    assert result["mae"] == pytest.approx(4)
    assert result["rmse"] == pytest.approx(np.sqrt(18))
    assert result["r2"] == pytest.approx(0.73)
    perfect = price_metrics(frame.next_close, frame.next_close)
    assert perfect["r2"] == pytest.approx(1)
    np.testing.assert_allclose(restore_price([100, 100], np.log([1.1, 0.9])), [110, 90])


@pytest.mark.parametrize("values", [[float("nan")], [float("inf")]])
def test_invalid_forecasts_are_rejected(values):
    with pytest.raises(ValueError):
        restore_price([100.0], values)


def test_predict_rejects_missing_latest_source(tmp_path):
    dates = pd.bdate_range("2024-01-01", periods=100)
    close = 50 + np.sin(np.arange(100) / 3)
    prices = pd.DataFrame(
        dict(
            time=dates,
            open=close - 0.1,
            high=close + 0.4,
            low=close - 0.5,
            close=close,
            volume=np.arange(100) + 1000,
        )
    )
    input_path = tmp_path / "prices.csv"
    prices.to_csv(input_path, index=False)
    features = build_feature_table(prices)
    supplement = pd.DataFrame({"date": features.date})
    for column in MODEL_SUPPLEMENTAL_COLUMNS:
        supplement[column] = 1.0
    supplement.loc[supplement.index[-1], "usd_vnd_rate"] = np.nan
    supplement_path = tmp_path / "supplement.csv"
    supplement.to_csv(supplement_path, index=False)
    model = Ridge().fit(
        pd.DataFrame({"usd_vnd_rate": [1.0, 2.0]}), [0.001, 0.003]
    )
    joblib.dump(
        dict(model=model, model_name="Ridge", feature_columns=["usd_vnd_rate"]),
        tmp_path / "best_regressor.joblib",
    )
    with pytest.raises(ValueError, match="Latest session is missing"):
        predict_latest(
            input_path, tmp_path, tmp_path / "prediction.json", supplement_path
        )
    supplement.loc[supplement.index[-1], "usd_vnd_rate"] = 1
    supplement.to_csv(supplement_path, index=False)
    result = predict_latest(
        input_path, tmp_path, tmp_path / "prediction.json", supplement_path
    )
    expected = model.predict(pd.DataFrame({"usd_vnd_rate": [1.0]}))[0]
    assert result["predicted_next_log_return"] == pytest.approx(expected)
    assert result["predicted_next_close"] == pytest.approx(
        result["current_close"] * np.exp(expected)
    )
    assert not any("probability" in k or "direction" in k for k in result)


def test_main_choice_depends_only_on_cv():
    cv = pd.DataFrame(
        dict(
            config_id=[
                "ridge",
                "xgboost_price",
                "arima",
                "gru_20",
                "gru_60",
                "ridge_financial",
                "xgboost_financial",
                "gru_financial",
                "sarimax",
                "xgboost_macro",
            ],
            cv_mae_mean=[0.02, 0.04, 0.01, 0.06, 0.05, 0.04, 0.05, 0.03, 0.02, 0.001],
            test_mae=list(range(10)),
        )
    )
    main, selected = train.select_main_ids(cv)
    assert len(main) == 8 and "gru_60" in main and selected == "arima"
    assert "xgboost_macro" not in main and "gru_20" not in main
    cv["test_mae"] = -cv.test_mae
    assert train.select_main_ids(cv) == (main, selected)


def test_published_metrics_reconstruct_from_each_prediction():
    metrics = pd.read_csv(ROOT / "reports/all_test_metrics.csv")
    predictions = pd.read_csv(ROOT / "reports/test_predictions.csv")
    split = json.loads((ROOT / "reports/training_summary.json").read_text())["split"]
    reference = predictions.loc[predictions.config_id.eq(metrics.config_id.iloc[0])]
    expected_dates = reference.target_date.tolist()
    assert split["train_rows"] == 2576
    assert len(expected_dates) == split["test_rows"] == 455
    assert expected_dates == sorted(set(expected_dates))
    assert expected_dates[0] == split["test_target_date_start"]
    assert expected_dates[-1] == split["test_target_date_end"]
    assert len(metrics) == 10
    for row in metrics.itertuples():
        p = predictions.loc[predictions.config_id.eq(row.config_id)].copy()
        assert p.target_date.tolist() == expected_dates
        np.testing.assert_array_equal(p.actual_close, reference.actual_close)
        assert p.target_date.iloc[-1] == "2025-09-30"
        np.testing.assert_allclose(
            p.predicted_close,
            restore_price(p.current_close, p.predicted_log_return),
            rtol=1e-12,
        )
        frame = p.rename(
            columns={
                "actual_close": "next_close",
                "actual_log_return": "next_log_return",
            }
        )
        computed = evaluate_returns(frame, p.predicted_log_return.to_numpy())
        for name, value in computed.items():
            assert getattr(row, name) == pytest.approx(value, abs=1e-10)
        assert (
            row.tolerance_accuracy_0_5_percent
            <= row.tolerance_accuracy_1_percent
            <= row.tolerance_accuracy_2_percent
        )


def test_tables_artifacts_and_fixed_two_branch_design():
    groups = feature_groups()
    assert list(map(len, groups.values())) == [32, 38, 42]
    for name, count in [
        ("branch_comparison", 4),
        ("ablation", 3),
        ("lookback", 2),
        ("statistical_extension", 2),
    ]:
        assert len(pd.read_csv(ROOT / f"reports/{name}.csv")) == count
    plan = json.loads((ROOT / "reports/experiment_plan.json").read_text())
    cv = pd.read_csv(ROOT / "reports/cv_summary.csv")
    assert train.select_main_ids(cv) == (plan["main_ids"], plan["selected_id"])
    configurations = plan["selected_configurations"]
    pairs = plan["branch_pairs"]
    assert list(pairs) == ["ridge", "xgboost", "gru", "arima"]
    for family in ("ridge", "xgboost", "gru"):
        price, financial = pairs[family]
        assert configurations[price] == configurations[financial]
    assert configurations["xgboost_macro"] == configurations["xgboost_price"]
    assert configurations["arima"]["order"] == configurations["sarimax"]["order"]
    manifest = json.loads((ROOT / "reports/evaluation_manifest.json").read_text())
    by_config = {row["config_id"]: row for row in manifest}
    for family in ("ridge", "xgboost", "gru"):
        price, financial = pairs[family]
        assert by_config[price]["feature_columns"] == groups["price_32"]
        assert by_config[financial]["feature_columns"] == groups["financial_42"]
    assert by_config["arima"]["feature_columns"] == []
    assert by_config["sarimax"]["feature_columns"] == MODEL_SUPPLEMENTAL_COLUMNS
    comparison = pd.read_csv(ROOT / "reports/branch_comparison.csv")
    assert comparison.comparison_family.tolist() == list(pairs)
    metrics = pd.read_csv(ROOT / "reports/all_test_metrics.csv").set_index("config_id")
    for row in comparison.itertuples():
        assert [row.config_id_price, row.config_id_financial] == pairs[row.comparison_family]
        for branch in ("price", "financial"):
            config = getattr(row, f"config_id_{branch}")
            for measure in ("mae", "rmse", "r2"):
                assert getattr(row, f"{measure}_{branch}") == pytest.approx(metrics.loc[config, measure])
        assert row.mae_delta_vnd == pytest.approx(1000 * (row.mae_financial - row.mae_price))
    assert {p.stem for p in (ROOT / "models/evaluation").glob("*.joblib")} == set(by_config)
    assert len(by_config) == 10
    assert not (ROOT / "models/best_classifier.joblib").exists()
    assert set(pd.read_csv(ROOT / "reports/cv_fold_metrics.csv").fold) == set(
        range(1, 6)
    )


def test_released_arima_predicts_next_session_from_its_refitted_state(tmp_path):
    models = ROOT / "models"
    summary = json.loads((ROOT / "reports/training_summary.json").read_text())
    artifact = joblib.load(models / "best_regressor.joblib")
    assert artifact["config_id"] == summary["selected_model"]["config_id"] == "arima"
    assert artifact["trained_through_target_date"] == summary["split"]["test_target_date_end"]
    assert artifact["training_context_rows"] == summary["split"]["labeled_rows"]

    forecast = predict_latest(train.DEFAULT_INPUT, models, tmp_path / "prediction.json")
    expected_return = artifact["model"].forecast(steps=1)[0] / artifact["target_scale"]
    assert forecast["predicted_next_log_return"] == pytest.approx(expected_return)
    assert forecast["predicted_next_close"] == pytest.approx(
        forecast["current_close"] * np.exp(expected_return)
    )
