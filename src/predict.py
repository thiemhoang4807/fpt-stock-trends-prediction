"""Estimate the next FPT closing price from the latest observed session."""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from features import (
    RESEARCH_END_DATE,
    REQUIRED_COLUMNS,
    build_feature_table,
    load_price_data,
)
from fetch_data import verify_snapshot
from metrics import restore_price
from prepare import merge_supplemental
from sequence_models import predict_sequence_artifact, predict_statistical_artifact

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT / "data" / "raw" / "fpt" / "fpt_historical_price.csv"
DEFAULT_SUPPLEMENTAL = ROOT / "data" / "processed" / "fpt_multisource_features.csv"
SNAPSHOT_LINEAGE = ROOT / "reports" / "data_lineage.json"
PRICE_BASIS = "adjusted-thousand-vnd"
SNAPSHOT_NEXT_SESSION = "2025-10-01"
PRICE_COLUMNS = ["open", "high", "low", "close"]
HISTORICAL_OHLC_EXCEPTIONS = ("2007-08-17", "2009-06-10", "2009-12-07")


def _session_date(value: str, field: str) -> pd.Timestamp:
    try:
        parsed = date.fromisoformat(value)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{field} must use YYYY-MM-DD") from error
    if parsed.isoformat() != value:
        raise ValueError(f"{field} must use YYYY-MM-DD")
    return pd.Timestamp(parsed)


def _forecast_input(input_path, snapshot, as_of, calendar_path, price_basis):
    """Use the frozen adjusted history and allow only a declared extension."""
    data = load_price_data(input_path, end=None)
    dates = pd.DatetimeIndex(data["time"])
    if dates.tz is not None or not dates.equals(dates.normalize()):
        raise ValueError("OHLCV dates must be daily session dates without times or timezones")

    cutoff = pd.Timestamp(RESEARCH_END_DATE)
    origin = _session_date(as_of or RESEARCH_END_DATE, "as-of date")
    if dates[-1] != origin:
        raise ValueError(
            f"Last input session is {dates[-1].date()}, expected {origin.date()}. "
            "Set --as-of to the intended last session and provide data only through that date."
        )
    if len(data) < 50:
        raise ValueError("At least 50 observed sessions are needed for the price indicators")
    if price_basis is not None and price_basis != PRICE_BASIS:
        raise ValueError(f"Expected price basis {PRICE_BASIS}")
    if origin > cutoff and price_basis != PRICE_BASIS:
        raise ValueError(f"Extended OHLCV requires --price-basis {PRICE_BASIS}")

    known = snapshot.loc[snapshot.time.le(origin)]
    historical = data.loc[data.time.le(cutoff)]
    if not pd.DatetimeIndex(historical.time).equals(pd.DatetimeIndex(known.time)):
        raise ValueError("OHLCV must preserve all verified snapshot sessions through the as-of date")
    lower = data[["open", "close"]].min(axis=1)
    upper = data[["open", "close"]].max(axis=1)
    invalid = (data.low.gt(lower) | data.high.lt(upper)) & ~data.time.isin(
        pd.to_datetime(HISTORICAL_OHLC_EXCEPTIONS)
    )
    if invalid.any():
        raise ValueError(f"Invalid OHLC envelope on {data.loc[invalid, 'time'].iloc[0].date()}")
    columns = list(REQUIRED_COLUMNS[1:])
    if not np.allclose(historical[columns], known[columns], rtol=0, atol=1e-8):
        raise ValueError(
            "Historical OHLCV does not match the verified snapshot values or adjusted-thousand-VND basis"
        )

    known_sessions = pd.DatetimeIndex(snapshot.time).append(
        pd.DatetimeIndex([SNAPSHOT_NEXT_SESSION])
    )
    if origin <= cutoff:
        next_session = known_sessions[known_sessions.searchsorted(origin, side="right")]
        return data, origin, next_session, "verified_snapshot_calendar"

    if calendar_path is None:
        raise ValueError("Extended OHLCV requires --calendar with HOSE sessions and the next session")
    calendar = pd.read_csv(calendar_path, dtype=str)
    if list(calendar.columns) != ["date"]:
        raise ValueError("HOSE calendar CSV must have exactly one column named date")
    sessions = pd.DatetimeIndex([_session_date(day, "calendar date") for day in calendar.date])
    if not sessions.is_monotonic_increasing or sessions.has_duplicates:
        raise ValueError("HOSE calendar dates must be unique and in chronological order")
    if (sessions.dayofweek >= 5).any():
        raise ValueError("This forecast mode supports HOSE calendars with weekday sessions")
    if cutoff not in sessions or origin not in sessions or sessions[-1] <= origin:
        raise ValueError("HOSE calendar must include the snapshot cutoff, the as-of date and a later session")
    verified_overlap = known_sessions[(known_sessions >= sessions[0]) & (known_sessions <= cutoff)]
    if not sessions[sessions <= cutoff].equals(verified_overlap):
        raise ValueError("HOSE calendar conflicts with historical snapshot sessions")
    next_after_cutoff = sessions[sessions.searchsorted(cutoff, side="right")]
    if next_after_cutoff != pd.Timestamp(SNAPSHOT_NEXT_SESSION):
        raise ValueError("HOSE calendar conflicts with the verified session following the cutoff")
    expected = sessions[(sessions > cutoff) & (sessions <= origin)]
    if not dates[dates > cutoff].equals(expected):
        raise ValueError("Extended OHLCV dates must match all declared HOSE sessions through the as-of date")
    # Detect gross unit or basis jumps in bars beyond the verified prefix.
    added = data.time.gt(cutoff)
    ratios = data[PRICE_COLUMNS].div(data.close.shift(), axis=0).loc[added]
    if ((ratios < 0.5) | (ratios > 2)).any().any():
        raise ValueError("Extended OHLC prices have a scale jump. Verify the adjusted price basis.")
    next_session = sessions[sessions.searchsorted(origin, side="right")]
    return data, origin, next_session, "declared_hose_calendar"


def predict_latest(
    input_path: Path,
    models_dir: Path,
    output_path: Path,
    supplemental_path: Path = DEFAULT_SUPPLEMENTAL,
    *,
    as_of: str | None = None,
    calendar_path: Path | None = None,
    price_basis: str | None = None,
) -> dict:
    lineage = json.loads(SNAPSHOT_LINEAGE.read_text(encoding="utf-8"))
    verified = verify_snapshot(DEFAULT_INPUT, expected_last_date=RESEARCH_END_DATE)
    snapshot_hash = verified["sha256"]
    if snapshot_hash != lineage.get("sha256"):
        raise ValueError("The reference OHLCV snapshot no longer matches its recorded SHA-256")
    snapshot = load_price_data(DEFAULT_INPUT, end=RESEARCH_END_DATE)
    data, origin, next_session, calendar = _forecast_input(
        input_path, snapshot, as_of, calendar_path, price_basis
    )
    regressor = joblib.load(models_dir / "best_regressor.joblib")
    if regressor.get("price_snapshot_sha256", snapshot_hash) != snapshot_hash:
        raise ValueError("The model was trained with a different OHLCV snapshot")
    trained_through = _session_date(
        regressor.get("trained_through_target_date"), "model training target cutoff"
    )
    if origin < trained_through:
        raise ValueError(
            f"Forecast origin {origin.date()} predates the fitted target cutoff {trained_through.date()}"
        )
    table = build_feature_table(data)
    required_columns = set(regressor["feature_columns"])
    if not required_columns.issubset(table.columns):
        table, _ = merge_supplemental(table, supplemental_path)
    if not required_columns.issubset(table.columns):
        missing = sorted(required_columns - set(table.columns))
        raise ValueError(
            f"Không thể tạo các đặc trưng cần cho mô hình đã lưu: {missing}"
        )
    if table.empty or table["date"].iat[-1] != origin:
        raise ValueError("The last raw session has incomplete technical features")
    latest = table.iloc[[-1]]
    missing_latest = sorted(
        column for column in required_columns if latest[column].isna().any()
    )
    if missing_latest:
        raise ValueError(f"Latest session is missing required inputs: {missing_latest}")
    if regressor.get("model_kind") == "statistical" and required_columns:
        forecast_context = table.loc[
            table.date.ge(trained_through), sorted(required_columns)
        ]
        if forecast_context.isna().any().any():
            raise ValueError("Required supplemental data is missing in the statistical update history")

    def forecast(artifact):
        kind = artifact.get("model_kind", "tabular")
        if kind == "sequence":
            return float(predict_sequence_artifact(artifact, table)[0])
        if kind == "statistical":
            return float(predict_statistical_artifact(artifact, table)[0])
        return float(artifact["model"].predict(latest[artifact["feature_columns"]])[0])

    predicted_log_return = forecast(regressor)
    current_close = float(latest["current_close"].iloc[0])
    predicted_close = float(restore_price([current_close], [predicted_log_return])[0])
    result = {
        "as_of_session": str(origin.date()),
        "target_session": str(next_session.date()),
        "target_calendar": calendar,
        "prediction_target": "next scheduled HOSE trading session",
        "price_unit": "thousand VND per share",
        "price_basis": PRICE_BASIS,
        "model": regressor["model_name"],
        "trained_through_target_date": str(trained_through.date()),
        "feature_level": regressor.get("feature_level", "price_32"),
        "current_close": current_close,
        "predicted_next_log_return": predicted_log_return,
        "predicted_next_close": predicted_close,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return result


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Predict FPT's next observed trading-session close."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--models", type=Path, default=ROOT / "models")
    parser.add_argument("--supplemental", type=Path, default=DEFAULT_SUPPLEMENTAL)
    parser.add_argument(
        "--as-of", help="Expected last observed session, YYYY-MM-DD (default: snapshot cutoff)"
    )
    parser.add_argument(
        "--calendar", type=Path, help="HOSE session CSV with a date column for dates after the snapshot"
    )
    parser.add_argument(
        "--price-basis", choices=[PRICE_BASIS], help="Confirm extended prices match the snapshot basis"
    )
    parser.add_argument(
        "--output", type=Path, default=ROOT / "reports" / "latest_prediction.json"
    )
    args = parser.parse_args()
    try:
        predict_latest(
            args.input,
            args.models,
            args.output,
            args.supplemental,
            as_of=args.as_of,
            calendar_path=args.calendar,
            price_basis=args.price_basis,
        )
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
