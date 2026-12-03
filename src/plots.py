"""Draw the experiment figures from one-session forecasts or saved report tables."""

from pathlib import Path
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
EXPERIMENT_TITLES = {
    "main_benchmark": "So sánh hai nhánh dữ liệu dự báo FPT",
    "ablation": "XGBoost khi bổ sung từng nhóm dữ liệu",
    "statistical_extension": "Đối sánh ARIMA và SARIMAX",
    "lookback": "GRU với cửa sổ 20 và 60 phiên",
}
FEATURE_LABELS = {
    "price_32": "32 biến FPT",
    "macro_38": "38 biến (+ thị trường, vĩ mô)",
    "financial_42": "42 biến (+ tài chính)",
}
FAMILY_LABELS = {
    "ridge": "Ridge",
    "xgboost": "XGBoost",
    "gru": "GRU",
    "arima": "ARIMA / SARIMAX",
    "last_close": "Last-Close",
}
BRANCH_STYLES = {
    "price_only": ("Nhánh 1 (dữ liệu FPT)", "#0072b2", "--"),
    "macro_fundamental": ("Nhánh 2 (thêm dữ liệu bổ trợ)", "#d55e00", "-"),
    "shared": ("Last-Close (mốc chung)", "#68707d", ":"),
}
COLORS = ("#0072b2", "#68707d", "#d55e00")
LINE_STYLES = ("--", "-.", "-")
ACTUAL_COLOR = "#252a31"


def _format_dates(ax):
    locator = mdates.AutoDateLocator(minticks=4, maxticks=8)
    ax.xaxis.set_major_locator(locator)
    ax.xaxis.set_major_formatter(
        mdates.ConciseDateFormatter(
            locator, formats=["%Y", "%m/%Y", "%d/%m", "%H:%M", "%H:%M", "%S"]
        )
    )


def _benchmark_prices(frame, curves, figures_dir):
    families = list(FAMILY_LABELS)
    fig, axes = plt.subplots(
        len(families), 2, figsize=(12.5, 10.5), sharex="col", layout="constrained"
    )
    fig.suptitle("Giá thực tế và giá dự báo của hai nhánh", weight="bold", fontsize=15)
    baseline = curves[frame.loc[frame.branch.eq("shared"), "config_id"].item()]
    legend = {}
    for row, family in enumerate(families):
        comparisons = frame.loc[frame.comparison_family.eq(family)]
        axes[row, 0].set_ylabel(FAMILY_LABELS[family], weight="bold")
        for col, zoom in enumerate((False, True)):
            ax = axes[row, col]
            actual = baseline.tail(80) if zoom else baseline
            (legend["Giá thực tế"],) = ax.plot(
                actual.target_date,
                actual.actual_close,
                color=ACTUAL_COLOR,
                lw=1.4,
            )
            for record in comparisons.itertuples():
                forecast = curves[record.config_id]
                if zoom:
                    forecast = forecast.tail(80)
                label, color, style = BRANCH_STYLES[record.branch]
                (legend[label],) = ax.plot(
                    forecast.target_date,
                    forecast.predicted_close,
                    color=color,
                    linestyle=style,
                    lw=1.15,
                )
            ax.grid(alpha=0.2)
    axes[0, 0].set_title(f"Toàn bộ {len(baseline)} phiên Test", pad=10, fontsize=11)
    axes[0, 1].set_title("80 phiên Test cuối", pad=10, fontsize=11)
    for ax in axes[-1]:
        _format_dates(ax)
    fig.supylabel("Giá đóng cửa (nghìn VND/cổ phiếu)", fontsize=10)
    fig.legend(legend.values(), legend.keys(), loc="outside lower center", ncol=4)
    fig.savefig(figures_dir / "main_benchmark_prices.png", dpi=190)
    plt.close(fig)


def _benchmark_metrics(frame, figures_dir):
    """Use the same model rows and branch colors on each metric panel."""
    fig, axes = plt.subplots(1, 3, figsize=(13.6, 4.9), layout="constrained")
    fig.suptitle(EXPERIMENT_TITLES["main_benchmark"], weight="bold", fontsize=15)
    y = np.arange(len(FAMILY_LABELS))
    positions = dict(zip(FAMILY_LABELS, y))
    offsets = {"price_only": -0.17, "macro_fundamental": 0.17, "shared": 0}
    for ax, (column, title) in zip(axes[:2], (("mae", "MAE"), ("rmse", "RMSE"))):
        for branch, (label, color, _) in BRANCH_STYLES.items():
            part = frame.loc[frame.branch.eq(branch)]
            bars = ax.barh(
                part.comparison_family.map(positions) + offsets[branch],
                part[column],
                height=0.28,
                color=color,
                label=label,
            )
            ax.bar_label(bars, fmt="%.4f", padding=4, fontsize=8)
        ax.set_title(f"{title} giá trên Test ↓", fontsize=11)
        ax.set_xlabel("Nghìn VND/cổ phiếu", fontsize=9)
        ax.set_xlim(0, frame[column].max() * 1.24)

    paired_mae = frame.pivot(index="comparison_family", columns="branch", values="mae")
    delta = 1000 * (paired_mae["macro_fundamental"] - paired_mae["price_only"])
    delta = delta.dropna()
    bars = axes[2].barh(delta.index.map(positions), delta, height=0.4, color="#68707d")
    axes[2].bar_label(bars, fmt="%+.2f", padding=4, fontsize=8)
    axes[2].axvline(0, color=ACTUAL_COLOR, lw=0.8)
    axes[2].margins(x=0.24)
    axes[2].set_title("Chênh lệch MAE trên Test · N2 − N1", fontsize=11)
    axes[2].set_xlabel("VND/cổ phiếu", fontsize=9)
    for ax in axes:
        ax.set_yticks(y, FAMILY_LABELS.values(), fontsize=9)
        ax.set_ylim(y[-1] + 0.6, -0.6)
        ax.set_axisbelow(True)
        ax.grid(axis="x", alpha=0.2)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="outside lower center", ncol=3)
    fig.savefig(figures_dir / "main_benchmark_metrics.png", dpi=190)
    plt.close(fig)


def _price_chart(name, frames, figures_dir):
    fig, axes = plt.subplots(2, 1, figsize=(12, 7), layout="constrained")
    fig.suptitle(EXPERIMENT_TITLES[name], weight="bold", fontsize=15)
    colors = COLORS if name == "ablation" else (COLORS[0], COLORS[2])
    for ax, zoom in zip(axes, (False, True)):
        actual = frames[0].tail(80) if zoom else frames[0]
        ax.plot(
            actual.target_date,
            actual.actual_close,
            color=ACTUAL_COLOR,
            lw=1.7,
            label="Giá thực tế",
            zorder=5,
        )
        for index, frame in enumerate(frames):
            frame = frame.tail(80) if zoom else frame
            if name == "ablation":
                label = FEATURE_LABELS[frame.feature_level.iloc[0]]
            else:
                label = frame.model.iloc[0]
            ax.plot(
                frame.target_date,
                frame.predicted_close,
                label=label,
                color=colors[index],
                linestyle=LINE_STYLES[index],
                lw=1.15,
            )
        _format_dates(ax)
        ax.set_ylabel("Nghìn VND/cổ phiếu")
        scope = "80 phiên Test cuối" if zoom else f"Toàn bộ {len(actual)} phiên Test"
        ax.set_title(scope, loc="left", fontsize=11)
        ax.grid(alpha=0.2)
    axes[0].legend(ncol=3, fontsize=9, loc="upper left")
    fig.savefig(figures_dir / f"{name}_prices.png", dpi=190)
    plt.close(fig)


def _metric_chart(name, frame, figures_dir):
    if name == "ablation":
        labels = frame.feature_level.map(
            {
                "price_32": "32 biến\nFPT",
                "macro_38": "38 biến\n+ Thị trường, vĩ mô",
                "financial_42": "42 biến\n+ Tài chính",
            }
        )
    else:
        labels = frame.model
    fig, axes = plt.subplots(1, 3, figsize=(13, 4.6), layout="constrained")
    fig.suptitle(EXPERIMENT_TITLES[name], weight="bold", fontsize=15)
    measures = [
        (
            frame.cv_mae_mean,
            frame.cv_mae_std,
            "MAE giá qua 5 lượt CV\nTrung bình ± độ lệch chuẩn",
            "Nghìn VND/cổ phiếu",
            4,
        ),
        (frame.mae, None, "MAE giá trên Test", "Nghìn VND/cổ phiếu", 4),
        (
            frame.rmse,
            None,
            "RMSE giá trên Test",
            "Nghìn VND/cổ phiếu",
            4,
        ),
    ]
    x = np.arange(len(frame))
    for ax, (values, errors, title, unit, places) in zip(axes, measures):
        bars = ax.bar(x, values, yerr=errors, capsize=4, color=COLORS[:len(frame)])
        ax.bar_label(bars, fmt=f"%.{places}f", padding=3, fontsize=8)
        ax.set_xticks(x, labels, fontsize=9)
        ax.set_title(title, fontsize=11)
        ax.set_ylabel(unit)
        ax.set_axisbelow(True)
        ax.grid(axis="y", alpha=0.2)
        ax.margins(y=0.14)
    fig.savefig(figures_dir / f"{name}_metrics.png", dpi=190)
    plt.close(fig)


def draw_experiments(metrics, predictions, experiments, figures_dir):
    figures_dir.mkdir(parents=True, exist_ok=True)
    curves = {
        config: frame.assign(target_date=pd.to_datetime(frame.target_date)).sort_values(
            "target_date"
        )
        for config, frame in predictions.groupby("config_id")
    }
    indexed = metrics.set_index("config_id")
    benchmark = indexed.loc[experiments["main_benchmark"]].reset_index()
    _benchmark_prices(benchmark, curves, figures_dir)
    _benchmark_metrics(benchmark, figures_dir)
    for name in ("ablation", "statistical_extension"):
        _price_chart(name, [curves[config] for config in experiments[name]], figures_dir)

    for name in ("ablation", "lookback"):
        _metric_chart(name, indexed.loc[experiments[name]], figures_dir)


if __name__ == "__main__":
    reports = ROOT / "reports"
    summary = json.loads((reports / "training_summary.json").read_text(encoding="utf-8"))
    experiments = {"main_benchmark": summary["main_model_ids"]}
    experiments.update(
        (name, pd.read_csv(reports / f"{name}.csv").config_id.tolist())
        for name in ("ablation", "statistical_extension", "lookback")
    )
    draw_experiments(
        pd.read_csv(reports / "all_test_metrics.csv"),
        pd.read_csv(reports / "test_predictions.csv"),
        experiments,
        ROOT / "figures",
    )
