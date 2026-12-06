"""Refit selected Train folds and audit saved Test predictions by period.

Run after train.py. Train scores are in-sample. Validation models are fit on
each fold's Train only. Test diagnostics are descriptive and use saved forecasts.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from metrics import evaluate_returns, restore_price
from prepare import DEFAULT_INPUT, DEFAULT_SUPPLEMENTAL, build_experiment_table
from sequence_models import _context, _sequence_predictions, _windows
from train import _chronological_splits, cv_splits, fit_candidate

ROOT = Path(__file__).resolve().parents[1]
SCORE_COLUMNS = (
    "mae",
    "rmse",
    "r2",
    "mape_percent",
    "log_return_mae",
    "log_return_rmse",
    "log_return_r2",
)


def _scores(frame: pd.DataFrame, forecasts: np.ndarray) -> dict:
    row = evaluate_returns(frame, forecasts)
    return {
        **{name: row[name] for name in SCORE_COLUMNS},
        "rows": row["evaluation_rows"],
        "from_target_date": frame.target_date.min().date().isoformat(),
        "through_target_date": frame.target_date.max().date().isoformat(),
        "median_actual_close": float(frame.next_close.median()),
        "std_actual_log_return": float(frame.next_log_return.std(ddof=0)),
    }


def _in_sample_prediction(artifact: dict, table: pd.DataFrame, train: np.ndarray):
    # Drop the first observation to use the same sample for all families after
    # statistical state initialization. Parameters still come from the full fold Train.
    rows = train[1:]
    cols = artifact["feature_columns"]
    if artifact["model_kind"] == "tabular":
        return artifact["model"].predict(table.iloc[rows][cols])
    context, positions = _context(table)
    if artifact["model_kind"] == "sequence":
        windows, _ = _windows(context, cols, positions[rows], artifact["lookback"])
        return _sequence_predictions(artifact, windows)
    fitted = artifact["model"]
    full_fit = fitted.get_prediction(
        start=0, end=fitted.nobs - 1, information_set="predicted"
    )
    offsets = positions[rows] - positions[train[0]]
    return np.asarray(full_fit.predicted_mean)[offsets] / artifact["target_scale"]


def _fold_diagnostics(table: pd.DataFrame, plan: dict, reports: Path, output: Path):
    split, boundaries = _chronological_splits(table)
    if boundaries != plan["boundaries"]:
        raise ValueError("Inputs do not reproduce the saved Train–Test boundary")
    train_rows = np.flatnonzero(split["train"])
    manifest = json.loads(
        (reports / "evaluation_manifest.json").read_text(encoding="utf-8")
    )
    features = {row["config_id"]: row["feature_columns"] for row in manifest}
    candidates = pd.read_csv(reports / "cv_candidate_summary.csv")
    candidate_ids = {
        (row.config_id, json.dumps(json.loads(row.configuration), sort_keys=True)): row.candidate_id
        for row in candidates.itertuples()
    }
    saved = pd.read_csv(reports / "cv_fold_metrics.csv").set_index(
        ["config_id", "candidate_id", "fold"]
    )
    if not saved.index.is_unique:
        raise ValueError("Saved CV metrics contain duplicate configuration/fold rows")
    verified_metrics = [name for name in SCORE_COLUMNS if name in saved.columns]
    scores, gaps, deltas = [], [], []
    for fold, (train_indices, validation_indices) in enumerate(cv_splits(len(train_rows)), 1):
        train = train_rows[train_indices]
        val = train_rows[validation_indices]
        for family, pair in plan["branch_pairs"].items():
            validation_scores = []
            for branch, config_id in enumerate(pair, 1):
                spec = plan["selected_configurations"][config_id]
                candidate_id = candidate_ids[(config_id, json.dumps(spec, sort_keys=True))]
                published = saved.loc[(config_id, candidate_id, fold), verified_metrics]
                predicted, artifact = fit_candidate(
                    spec, table, features[config_id], train, val
                )
                validation_result = _scores(table.iloc[val], predicted)
                np.testing.assert_allclose(
                    [validation_result[name] for name in verified_metrics],
                    published.to_numpy(dtype=float),
                    rtol=1e-9,
                    atol=1e-12,
                    err_msg=f"Saved CV metrics differ for {config_id}, fold {fold}",
                )
                train_result = _scores(
                    table.iloc[train[1:]], _in_sample_prediction(artifact, table, train)
                )
                ids = dict(fold=fold, family=family, branch=branch, config_id=config_id)
                scores.append(dict(**ids, partition="Train", **train_result))
                scores.append(dict(**ids, partition="Validation", **validation_result))
                gaps.append({**ids, **{
                    f"validation_minus_train_{name}": validation_result[name] - train_result[name]
                    for name in SCORE_COLUMNS
                }})
                validation_scores.append(validation_result)
            n1, n2 = validation_scores
            deltas.append(dict(
                fold=fold, family=family,
                delta_mae_vnd=1000 * (n2["mae"] - n1["mae"]),
                delta_mape_pp=n2["mape_percent"] - n1["mape_percent"],
            ))
        print(f"Diagnostics fold {fold} complete", flush=True)
    pd.DataFrame(scores).to_csv(output / "train_validation.csv", index=False)
    pd.DataFrame(gaps).to_csv(output / "train_validation_gaps.csv", index=False)
    pd.DataFrame(deltas).to_csv(output / "paired_cv_delta.csv", index=False)


def _block_interval(deltas: np.ndarray, length: int) -> tuple[float, float]:
    # Circular paired blocks preserve nearby errors. These quantiles are a
    # descriptive sensitivity to regime and block length, not validation on new data.
    count = len(deltas)
    rng = np.random.default_rng(20261205)
    starts = rng.integers(count, size=(20_000, (count + length - 1) // length))
    blocks = (starts[..., None] + np.arange(length)) % count
    indices = blocks.reshape(len(starts), -1)[:, :count]
    low, high = np.quantile(deltas[indices].mean(axis=1), [0.025, 0.975])
    return float(low), float(high)


def _test_diagnostics(plan: dict, reports: Path, output: Path):
    forecasts = pd.read_csv(
        reports / "test_predictions.csv", parse_dates=["date", "target_date"]
    ).rename(columns={"actual_close": "next_close", "actual_log_return": "next_log_return"})
    quarters, deltas, intervals, shocks = [], [], [], []
    reference_columns = ["date", "target_date", "current_close", "next_close", "next_log_return"]
    for family, pair in plan["branch_pairs"].items():
        blocks = [
            forecasts.loc[forecasts.config_id.eq(config)]
            .sort_values("target_date")
            .reset_index(drop=True)
            for config in pair
        ]
        n1, n2 = blocks
        if len(n1) != plan["boundaries"]["test_rows"] or n1.target_date.duplicated().any():
            raise ValueError(f"Test rows are incomplete or duplicated for {family}")
        pd.testing.assert_frame_equal(n1[reference_columns], n2[reference_columns])
        periods = n1.target_date.dt.to_period("Q")
        top_count = int(np.ceil(len(n1) * 0.05))
        top = n1.next_log_return.abs().nlargest(top_count, keep="first").index
        observed_errors = []
        for config, rows in zip(pair, blocks, strict=True):
            restored = restore_price(rows.current_close, rows.predicted_log_return)
            np.testing.assert_allclose(restored, rows.predicted_close, rtol=1e-12)
            errors = 1000 * (rows.predicted_close - rows.next_close).abs()
            observed_errors.append(errors)
            for quarter, segment in rows.groupby(periods, sort=True):
                quarters.append(dict(
                    config_id=config,
                    quarter=str(quarter),
                    **_scores(segment, segment.predicted_log_return.to_numpy()),
                ))
            sse = errors.pow(2).sum()
            shocks.append(dict(
                config_id=config, top_rows=top_count, other_rows=len(rows) - top_count,
                top_mae_vnd=errors.loc[top].mean(), other_mae_vnd=errors.drop(top).mean(),
                top_sse_percent=100 * errors.loc[top].pow(2).sum() / (sse or np.nan),
            ))
        delta = observed_errors[1] - observed_errors[0]
        for quarter, segment in delta.groupby(periods, sort=True):
            deltas.append(dict(
                family=family, quarter=str(quarter), rows=len(segment),
                delta_mae_vnd=segment.mean(), n2_worse_rows=int(segment.gt(0).sum()),
            ))
        for length in (10, 20, 40):
            low, high = _block_interval(delta.to_numpy(), min(length, len(delta)))
            intervals.append(dict(
                family=family, block_length=min(length, len(delta)), rows=len(delta),
                delta_mae_vnd=delta.mean(), p02_5_vnd=low, p97_5_vnd=high,
            ))
    pd.DataFrame(quarters).to_csv(output / "quarterly_test.csv", index=False)
    pd.DataFrame(deltas).to_csv(output / "paired_quarterly_test.csv", index=False)
    pd.DataFrame(intervals).to_csv(output / "paired_block_sensitivity.csv", index=False)
    pd.DataFrame(shocks).to_csv(output / "test_shock_concentration.csv", index=False)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--supplemental", type=Path, default=DEFAULT_SUPPLEMENTAL)
    parser.add_argument("--reports", type=Path, default=ROOT / "reports")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    output = args.output if args.output is not None else args.reports / "diagnostics"
    plan = json.loads((args.reports / "experiment_plan.json").read_text(encoding="utf-8"))
    _, common, _ = build_experiment_table(args.input, args.supplemental)
    common = common.dropna(subset=["next_log_return"]).reset_index(drop=True)
    output.mkdir(parents=True, exist_ok=True)
    _fold_diagnostics(common, plan, args.reports, output)
    _test_diagnostics(plan, args.reports, output)
    print(f"Diagnostics saved: {output}")


if __name__ == "__main__":
    main()
