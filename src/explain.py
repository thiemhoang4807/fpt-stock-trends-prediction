"""Permutation explanations, supplemental SHAP, and observed error contexts."""

import json
from pathlib import Path
import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MaxNLocator, FormatStrFormatter
import numpy as np
import pandas as pd
import shap
from sklearn.inspection import permutation_importance
from sklearn.metrics import mean_absolute_error
from metrics import restore_price
from prepare import build_experiment_table, DEFAULT_INPUT, DEFAULT_SUPPLEMENTAL
from fetch_supplemental import load_market_closes

ROOT = Path(__file__).resolve().parents[1]


def error_cases(reports_dir, table):
    """Select three largest absolute price errors without inventing causes."""
    summary = json.loads((reports_dir / "training_summary.json").read_text())
    selected = summary["selected_model"]["config_id"]
    predictions = pd.read_csv(
        reports_dir / "test_predictions.csv", parse_dates=["date", "target_date"]
    )
    cases = predictions.loc[predictions.config_id.eq(selected)].copy()
    cases["absolute_price_error"] = abs(cases.actual_close - cases.predicted_close)
    cases = cases.nlargest(3, "absolute_price_error").copy()
    for key in ["volatility_20d", "rsi_14"]:
        if key in table:
            cases[key] = cases.date.map(table.set_index("date")[key])
    cases["actual_change_percent"] = np.expm1(cases.actual_log_return) * 100
    cases["predicted_change_percent"] = np.expm1(cases.predicted_log_return) * 100
    # Same-session market returns describe errors AFTER evaluation; they are not inputs.
    index = load_market_closes()
    returns = index.set_index("time").close.pct_change() * 100
    cases["vnindex_same_session_change_percent"] = cases.target_date.map(returns)
    cases["interpretation"] = (
        "Observed next-session move is much larger than the model forecast. "
        "Market co-movement is descriptive; the data alone do not identify a news cause."
    )
    cases.to_csv(reports_dir / "error_cases.csv", index=False)
    return cases


def _report_permutation(estimator, X, test, title, csv_path, figure_path):
    current_close = test.current_close.to_numpy()

    def negative_price_mae(model, features, actual_price):
        # Only shuffle the model input. The known price used to invert the
        # target stays attached to its original session, including for close.
        prices = restore_price(current_close, model.predict(features))
        return -mean_absolute_error(actual_price, prices)

    perm = permutation_importance(
        estimator,
        X,
        test.next_close,
        scoring=negative_price_mae,
        n_repeats=10,
        random_state=42,
        n_jobs=1,
    )
    permutation = pd.DataFrame(
        dict(
            feature=X.columns,
            importance_mean=perm.importances_mean,
            importance_std=perm.importances_std,
        )
    ).sort_values("importance_mean", ascending=False)
    permutation.to_csv(csv_path, index=False)
    fig, ax = plt.subplots(figsize=(10, 6))
    top = permutation.head(15).iloc[::-1]
    ax.barh(top.feature, top.importance_mean, xerr=top.importance_std, color="#4178a5")
    ax.axvline(0, color="black", lw=0.8)
    ax.set(
        title=title,
        xlabel="Mức tăng MAE giá (nghìn VND/cổ phiếu, 10 lượt)",
    )
    fig.tight_layout()
    fig.savefig(figure_path, dpi=180)
    plt.close(fig)


def explain(
    reports_dir=ROOT / "reports",
    figures_dir=ROOT / "figures",
    models_dir=ROOT / "models",
):
    _, table, _ = build_experiment_table(DEFAULT_INPUT, DEFAULT_SUPPLEMENTAL)
    table.attrs = {}
    table = table.dropna(subset=["next_log_return"]).reset_index(drop=True)
    summary = json.loads((reports_dir / "training_summary.json").read_text(encoding="utf-8"))
    split = summary["split"]
    train = table.loc[table.target_date.between(
        split["train_target_date_start"], split["train_target_date_end"]
    )]
    test = table.loc[table.target_date.between(
        split["test_target_date_start"], split["test_target_date_end"]
    )]
    if len(train) != split["train_rows"] or len(test) != split["test_rows"]:
        raise ValueError("Feature dates do not match the saved Train/Test split")
    xgb = {}
    for config, suffix, title in (
        ("xgboost_price", "", "XGBoost · Nhánh 1 · 32 biến · Test"),
        ("xgboost_market_macro", "_market_macro", "XGBoost · Nhánh 2 · 38 biến · Test"),
    ):
        artifact = joblib.load(models_dir / "evaluation" / f"{config}.joblib")
        xgb[config] = artifact
        _report_permutation(
            artifact["model"], test[artifact["feature_columns"]], test,
            title, reports_dir / f"permutation_importance{suffix}.csv",
            figures_dir / f"permutation_importance{suffix}.png",
        )
    artifact = xgb["xgboost_price"]
    estimator, columns = artifact["model"], artifact["feature_columns"]
    X = test[columns]
    background = train[columns].sample(min(100, len(train)), random_state=42)
    sample = X.iloc[np.linspace(0, len(X) - 1, min(150, len(X))).astype(int)]
    explainer = shap.TreeExplainer(
        estimator, data=background, feature_perturbation="interventional"
    )
    values = explainer(sample, check_additivity=True)
    pd.DataFrame(
        dict(feature=columns, mean_absolute_shap=np.abs(values.values).mean(axis=0))
    ).sort_values("mean_absolute_shap", ascending=False).to_csv(
        reports_dir / "shap_importance.csv", index=False
    )
    shap.summary_plot(values.values, sample, show=False, max_display=15)
    figure = plt.gcf()
    figure.set_size_inches(11, 7.5)
    axis = figure.axes[0]
    axis.xaxis.set_major_locator(MaxNLocator(nbins=5))
    axis.xaxis.set_major_formatter(FormatStrFormatter("%.3f"))
    axis.set_xlabel("SHAP contribution to predicted log return")
    plt.tight_layout()
    plt.savefig(figures_dir / "appendix_shap.png", dpi=180, bbox_inches="tight")
    plt.close()
    cases = error_cases(reports_dir, table)
    result = dict(
        explained_model="xgboost_price",
        permutation_models=list(xgb),
        fit_scope=artifact["fit_scope"],
        permutation_metric="increase in Test closing-price MAE with each session's conversion anchor fixed",
        repeats=10,
        shap_background="100 Train rows",
        shap_sample_rows=len(sample),
        error_model=summary["selected_model"]["config_id"],
        error_selection="three largest absolute price errors on final Test",
        error_dates=cases.target_date.dt.strftime("%Y-%m-%d").tolist(),
        interpretation="Post-hoc explanation only; do not use these Test importances to tune the current model.",
    )
    (reports_dir / "explainability_summary.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8"
    )
    return result


if __name__ == "__main__":
    print(json.dumps(explain(), indent=2))
