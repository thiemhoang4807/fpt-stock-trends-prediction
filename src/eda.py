"""Dataset audit and exploratory plots for FPT daily OHLCV data."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from features import load_price_data

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT / "data" / "raw" / "fpt" / "fpt_historical_price.csv"


def _ohlc_violations(data):
    valid = (
        data["low"].le(data[["open", "close"]].min(axis=1))
        & data["high"].ge(data[["open", "close"]].max(axis=1))
        & data["low"].le(data["high"])
    )
    return data.loc[~valid, ["time", "open", "high", "low", "close"]]


def _sha256(path: Path) -> str:
    content = path.read_bytes().replace(b"\r\n", b"\n").replace(b"\r", b"\n")
    return hashlib.sha256(content).hexdigest()


def _draw_pipeline_overview(output_path: Path) -> None:
    """Show the shared evaluation and the two inputs compared in the report."""
    fig, ax = plt.subplots(figsize=(11.7, 6.1), layout="constrained")
    ax.set_axis_off()
    fig.suptitle("Dự báo giá đóng cửa FPT ở phiên kế tiếp", fontsize=17, weight="bold")
    boxes = [
        (0.50, 0.90, "Dữ liệu đã có tại cuối phiên t\nCùng lịch giao dịch, đến 30/09/2025", "#EEF2F6"),
        (
            0.26, 0.62,
            "NHÁNH 1 · 32 BIẾN\nGiá, khối lượng và kỹ thuật FPT\nRidge · XGBoost · GRU · Huber · ARIMA¹",
            "#DCEAF7",
        ),
        (
            0.74, 0.62,
            "NHÁNH 2 · 42 BIẾN\nThêm 6 biến thị trường, vĩ mô + 4 biến tài chính FPT\nRidge · XGBoost · GRU · Huber · SARIMAX¹",
            "#FCE9D8",
        ),
        (0.50, 0.34, "2.576 mẫu Train · chọn theo MAE qua 5 lượt CV\n455 mẫu Test · so với Last-Close giữ giá", "#E4F1E5"),
        (
            0.50, 0.13,
            "Ước lượng log return phiên t+1\nQuy đổi về giá đóng cửa, chấm MAE, RMSE và R²",
            "#FFF2CC",
        ),
    ]
    for x, y, label, color in boxes:
        ax.text(
            x,
            y,
            label,
            ha="center",
            va="center",
            fontsize=11,
            bbox=dict(boxstyle="round,pad=0.65", facecolor=color, edgecolor="#46637F"),
            transform=ax.transAxes,
        )
    for start, end in [
        ((0.40, 0.84), (0.26, 0.71)),
        ((0.60, 0.84), (0.74, 0.71)),
        ((0.26, 0.53), (0.38, 0.40)),
        ((0.74, 0.53), (0.62, 0.40)),
        ((0.50, 0.28), (0.50, 0.19)),
    ]:
        ax.annotate(
            "",
            xy=end,
            xytext=start,
            xycoords="axes fraction",
            arrowprops=dict(arrowstyle="->", lw=1.5, color="#46637F"),
        )
    ax.text(
        0.50, 0.01, "¹ ARIMA dùng chuỗi lợi nhuận FPT. SARIMAX thêm 10 biến ngoại sinh.",
        ha="center", va="bottom", color="#424C59", fontsize=10, transform=ax.transAxes,
    )
    fig.savefig(output_path, dpi=200)
    plt.close(fig)


def run_eda(input_path: Path, figures_dir: Path, reports_dir: Path) -> dict:
    data = load_price_data(input_path)
    daily_return = data["close"].pct_change().dropna()
    ohlc_errors = _ohlc_violations(data)
    figures_dir.mkdir(parents=True, exist_ok=True)
    reports_dir.mkdir(parents=True, exist_ok=True)
    _draw_pipeline_overview(figures_dir / "00_two_branch_pipeline.png")

    plt.figure(figsize=(12, 5))
    plt.plot(data["time"], data["close"], linewidth=1.0, color="#2457A7")
    plt.title("Giá đóng cửa FPT theo ngày")
    plt.xlabel("Ngày giao dịch")
    plt.ylabel("Close (nghìn VND/cổ phiếu)")
    plt.grid(alpha=0.25)
    plt.tight_layout()
    plt.savefig(figures_dir / "01_fpt_close.png", dpi=160)
    plt.close()

    plt.figure(figsize=(12, 5))
    plt.plot(data["time"], data["volume"], linewidth=0.8, color="#238B57")
    plt.yscale("symlog", linthresh=1.0)
    plt.title("Khối lượng giao dịch FPT theo ngày")
    plt.xlabel("Ngày giao dịch")
    plt.ylabel("Volume (symlog scale)")
    plt.grid(alpha=0.25)
    plt.tight_layout()
    plt.savefig(figures_dir / "02_fpt_volume.png", dpi=160)
    plt.close()

    plt.figure(figsize=(10, 5))
    plt.hist(daily_return, bins=60, color="#5D78A8", edgecolor="white", linewidth=0.3)
    plt.axvline(0.0, color="#B33A3A", linestyle="--", linewidth=1.0)
    plt.title("Phân phối lợi nhuận đóng cửa-ngày trên ngày của FPT")
    plt.xlabel("Simple return")
    plt.ylabel("Số phiên")
    plt.grid(axis="y", alpha=0.2)
    plt.tight_layout()
    plt.savefig(figures_dir / "03_daily_return_distribution.png", dpi=160)
    plt.close()

    q = daily_return.quantile([0.01, 0.25, 0.5, 0.75, 0.99])
    try:
        input_label = input_path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        input_label = input_path.name
    lineage_path = reports_dir / "data_lineage.json"
    lineage = (
        json.loads(lineage_path.read_text(encoding="utf-8"))
        if lineage_path.is_file()
        else {}
    )
    summary = {
        "input_file": input_label,
        "data_provider": lineage.get("provider", "VCI (Vietcap) via vnstock"),
        "price_unit": "nghìn VND/cổ phiếu; giữ nguyên thang giá VCI trả về",
        "volume_unit": "cổ phiếu",
        "data_sha256": _sha256(input_path),
        "historical_price_adjustment_factor": lineage.get(
            "historical_archive_cumulative_price_factor",
            lineage.get("price_adjustment_factor_applied_to_archive"),
        ),
        "row_count": int(len(data)),
        "columns": list(data.columns),
        "date_start": data["time"].min().strftime("%Y-%m-%d"),
        "date_end": data["time"].max().strftime("%Y-%m-%d"),
        "price_min": float(data[["open", "high", "low", "close"]].min().min()),
        "price_max": float(data[["open", "high", "low", "close"]].max().max()),
        "close_min": float(data["close"].min()),
        "close_max": float(data["close"].max()),
        "volume_min": int(data["volume"].min()),
        "volume_max": int(data["volume"].max()),
        "missing_values_by_column": {
            key: int(value) for key, value in data.isna().sum().items()
        },
        "duplicate_dates": int(data["time"].duplicated().sum()),
        "is_chronologically_sorted": bool(data["time"].is_monotonic_increasing),
        "zero_volume_sessions": int(data["volume"].eq(0).sum()),
        "ohlc_consistency_violations": int(len(ohlc_errors)),
        "ohlc_violation_dates": [d.strftime("%Y-%m-%d") for d in ohlc_errors["time"]],
        "daily_return_min": float(daily_return.min()),
        "daily_return_max": float(daily_return.max()),
        "daily_return_mean": float(daily_return.mean()),
        "daily_return_std": float(daily_return.std(ddof=1)),
        "daily_return_quantiles": {str(k): float(v) for k, v in q.items()},
        "figures": [
            "figures/01_fpt_close.png",
            "figures/02_fpt_volume.png",
            "figures/03_daily_return_distribution.png",
        ],
    }
    summary["regression_target"] = "next_log_return = ln(next_close/current_close)"
    audit_path = reports_dir / "data_audit.json"
    audit_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(
        description="Audit FPT OHLCV data and save EDA figures."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--figures", type=Path, default=ROOT / "figures")
    parser.add_argument("--reports", type=Path, default=ROOT / "reports")
    args = parser.parse_args()
    run_eda(args.input, args.figures, args.reports)


if __name__ == "__main__":
    main()
