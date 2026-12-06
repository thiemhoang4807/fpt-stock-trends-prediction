"""Normalize frozen public-source snapshots and align them without future filling."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd
from features import STUDY_START, load_price_data

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw" / "supplemental"
PRICE_PATH = ROOT / "data" / "raw" / "fpt" / "fpt_historical_price.csv"
DEFAULT_OUTPUT = ROOT / "data" / "processed" / "fpt_multisource_features.csv"
DEFAULT_END = "2025-09-30"
STUDY_CONTEXT_START = "2013-05-15"
MARKET_CANDIDATE_DIR = ROOT / "tmp" / "market_candidate"
WDI_VINTAGES_FILE = "wdi_annual_vintages.csv"
WDI_LINEAGE_FILE = "wdi_annual_vintages_lineage.json"

MARKET_FEATURE_COLUMNS = [
    "vnindex_return_1d",
    "vnindex_volatility_20d",
    "usd_vnd_rate",
    "gold_vnd_per_ounce",
]
WDI_COLUMNS = ["cpi_annual_inflation_pct", "gdp_usd"]
MODEL_SUPPLEMENTAL_COLUMNS = MARKET_FEATURE_COLUMNS + WDI_COLUMNS
# Financial exports are retained for source audit and are outside the model inputs.
FUNDAMENTAL_COLUMNS = [
    "fpt_net_revenue_vnd",
    "fpt_gross_profit_vnd",
    "fpt_ebit_vnd",
    "fpt_parent_net_profit_vnd",
]
MARKET_COLUMNS = MARKET_FEATURE_COLUMNS[:2]
# Each entry specifies the input columns, publication delay and maximum age.
ALIGNED_SOURCES = {
    "usd_vnd_daily.csv": ("usd_vnd", ["usd_vnd_rate"], 1, 10),
    "gold_xauusd_study.csv": ("gold", ["gold_usd_per_ounce"], 1, 10),
}
VNINDEX_API = "https://api.dnse.com.vn/chart-api/v2/ohlcs/index"


def normalize_vnindex_response(payload: dict, start: str, end: str) -> pd.DataFrame:
    """Normalize DNSE index bars in index points, never divide them by 1,000."""
    keys = ["t", "o", "h", "l", "c", "v"]
    if any(not isinstance(payload.get(key), list) for key in keys):
        raise ValueError("DNSE response must contain t/o/h/l/c/v arrays")
    if len({len(payload[key]) for key in keys}) != 1 or not payload["t"]:
        raise ValueError("DNSE response arrays must have equal, nonzero lengths")
    frame = pd.DataFrame({key: payload[key] for key in keys})
    frame["time"] = (
        pd.to_datetime(frame.pop("t"), unit="s", utc=True)
        .dt.tz_convert("Asia/Ho_Chi_Minh")
        .dt.tz_localize(None)
        .dt.normalize()
    )
    frame = frame.rename(
        columns={"o": "open", "h": "high", "l": "low", "c": "close", "v": "volume"}
    )
    frame = frame[["time", "open", "high", "low", "close", "volume"]]
    for column in frame.columns[1:]:
        frame[column] = pd.to_numeric(frame[column], errors="raise")
    if (
        not np.isfinite(frame.iloc[:, 1:].to_numpy(dtype=float)).all()
        or (frame[["open", "high", "low", "close"]] <= 0).any().any()
        or frame["volume"].lt(0).any()
    ):
        raise ValueError("VN-Index OHLCV contains non-finite or invalid values")
    if frame["time"].duplicated().any():
        raise ValueError("VN-Index response contains duplicate session dates")
    frame = (
        frame.loc[frame["time"].between(pd.Timestamp(start), pd.Timestamp(end))]
        .sort_values("time")
        .reset_index(drop=True)
    )
    if frame.empty:
        raise ValueError("VN-Index response has no rows in requested dates")
    return frame


def download_vnindex(
    raw_dir: Path = RAW_DIR, start: str = "2007-01-01", end: str = DEFAULT_END
) -> dict:
    """Fetch public DNSE index chart history; frozen CSV remains usable offline."""
    params = {
        "symbol": "VNINDEX",
        "resolution": "1D",
        "from": int(pd.Timestamp(start, tz="UTC").timestamp()),
        "to": int((pd.Timestamp(end, tz="UTC") + pd.Timedelta(days=1)).timestamp()),
    }
    url = VNINDEX_API + "?" + urlencode(params)
    with urlopen(
        Request(url, headers={"Accept": "application/json"}), timeout=30
    ) as response:
        content = response.read()
    frame = normalize_vnindex_response(json.loads(content), start, end)
    raw_dir.mkdir(parents=True, exist_ok=True)
    path = raw_dir / "vnindex_source.csv"
    frame.to_csv(path, index=False, date_format="%Y-%m-%d", lineterminator="\n")
    lineage = {
        "provider": "DNSE public index chart API",
        "url": url,
        "documentation": "https://developers.dnse.com.vn/docs/dnse/get-ohlc-history/",
        "documentation_note": "Provider documentation describes OHLC data generally; the exact public chart endpoint used is recorded in url.",
        "requested_start": start,
        "requested_end": end,
        "first_date": str(frame["time"].min().date()),
        "last_date": str(frame["time"].max().date()),
        "rows": len(frame),
        "price_unit": "index points",
        "volume_unit": "provider index traded volume, retained but not modeled",
        "response_sha256": hashlib.sha256(content).hexdigest(),
        "csv_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "limitation": "Historical provider precision varies; early bars have integer-point precision. Not a release-vintage archive.",
    }
    (raw_dir / "vnindex_lineage.json").write_text(
        json.dumps(lineage, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return lineage


def _parse_dates(values: pd.Series, fmt: str) -> pd.Series:
    result = pd.to_datetime(values, format=fmt, errors="coerce")
    return pd.Series(result, index=values.index).dt.normalize()


def _numeric(values: pd.Series, *, percent: bool = False) -> pd.Series:
    text = values.astype("string").str.strip().str.replace(",", "", regex=False)
    if percent:
        text = text.str.replace("%", "", regex=False)
    return pd.to_numeric(text, errors="coerce")


def _quarter_end(year: pd.Series, quarter: pd.Series) -> pd.Series:
    year_number = pd.to_numeric(year, errors="coerce")
    quarter_number = pd.to_numeric(quarter, errors="coerce")
    month = quarter_number * 3
    return pd.to_datetime(
        year_number.astype("Int64").astype("string")
        + "-"
        + month.astype("Int64").astype("string")
        + "-01",
        errors="coerce",
    ) + pd.offsets.MonthEnd(0)


def _period_end(period: str) -> pd.Timestamp:
    """Parse a YYYY-Qn reporting period for API export compatibility."""
    text = str(period).strip()
    if "-Q" not in text:
        return pd.Timestamp(int(text), 12, 31)
    year, quarter = text.split("-Q", maxsplit=1)
    quarter_number = int(quarter)
    if quarter_number not in (1, 2, 3, 4):
        raise ValueError(f"Kỳ báo cáo không hợp lệ: {period}")
    return pd.Timestamp(int(year), quarter_number * 3, 1) + pd.offsets.MonthEnd(0)


def _quarterly_fundamentals(frame: pd.DataFrame) -> pd.DataFrame:
    """Normalize a long-form financial API response when one is provided."""
    if frame.empty:
        return pd.DataFrame(columns=["time"])
    data = frame.copy()
    if {"period", "id", "value"}.issubset(data.columns):
        data["value"] = pd.to_numeric(data["value"], errors="coerce")
        data = data.pivot_table(
            index="period", columns="id", values="value", aggfunc="last"
        ).reset_index()
        data["time"] = data["period"].map(_period_end)
    if "time" not in data.columns:
        raise ValueError("Báo cáo tài chính phải có period hoặc time")
    mapping = {
        "IS_NET_REVENUE": "fpt_net_revenue_vnd",
        "IS_GROSS_PROFIT": "fpt_gross_profit_vnd",
        "IS_EBIT": "fpt_ebit_vnd",
        "IS_NET_PROFIT_AFTER_TAX_PARENT": "fpt_parent_net_profit_vnd",
    }
    selected = [column for column in mapping if column in data.columns]
    return (
        data[["time", *selected]]
        .rename(columns=mapping)
        .sort_values("time")
        .reset_index(drop=True)
    )


def trim_source_exports(raw_dir: Path, end: str) -> dict[str, int]:
    """Freeze vendor exports at the requested cutoff, retaining their schema."""
    date_specs = {
        "usd_vnd_source.csv": ("Ngày", "%d/%m/%Y"),
        "gold_xauusd_source.csv": ("Ngày", "%d/%m/%Y"),
        "vietnam_cpi_source.csv": ("Ngày Phát Hành", "%m/%d/%Y"),
    }
    removed = {}
    cutoff = pd.Timestamp(end)
    for filename, (column, fmt) in date_specs.items():
        path = raw_dir / filename
        frame = pd.read_csv(path)
        dates = _parse_dates(frame[column], fmt)
        if dates.isna().any():
            raise ValueError(f"Invalid source dates in {filename}")
        keep = dates.le(cutoff)
        removed[filename] = int((~keep).sum())
        frame.loc[keep].to_csv(path, index=False, lineterminator="\n")
    for filename in ("vietnam_gdp_source.csv", "fpt_income_statement_source.csv"):
        path = raw_dir / filename
        frame = pd.read_csv(path)
        if "GDP" in " ".join(frame.columns):
            keep = pd.to_numeric(frame["Year"], errors="raise").lt(cutoff.year)
        else:
            keep = _quarter_end(frame["Năm"], frame["Kỳ"]).le(cutoff)
        removed[filename] = int((~keep).sum())
        frame.loc[keep].to_csv(path, index=False, lineterminator="\n")
    return removed


def normalize_source_snapshots(
    raw_dir: Path = RAW_DIR, end: str = DEFAULT_END
) -> dict[str, dict]:
    """Convert vendor-export CSVs into stable, documented machine-readable tables."""
    end_date = pd.Timestamp(end).normalize()
    outputs: dict[str, pd.DataFrame] = {}
    specs = {
        "usd_vnd_source.csv": "usd_vnd_daily.csv",
        "gold_xauusd_source.csv": "gold_xauusd_daily.csv",
        "vietnam_cpi_source.csv": "vietnam_cpi.csv",
        "vietnam_gdp_source.csv": "vietnam_gdp.csv",
        "fpt_income_statement_source.csv": "fpt_fundamentals_quarterly.csv",
    }
    missing_files = [name for name in specs if not (raw_dir / name).is_file()]
    if missing_files:
        raise FileNotFoundError(f"Thiếu snapshot nguồn: {missing_files}")

    fx = pd.read_csv(raw_dir / "usd_vnd_source.csv")
    outputs["usd_vnd_daily.csv"] = pd.DataFrame(
        {
            "time": _parse_dates(fx["Ngày"], "%d/%m/%Y"),
            "usd_vnd_rate": _numeric(fx["Lần cuối"]),
        }
    )

    gold = pd.read_csv(raw_dir / "gold_xauusd_source.csv")
    outputs["gold_xauusd_daily.csv"] = pd.DataFrame(
        {
            "time": _parse_dates(gold["Ngày"], "%d/%m/%Y"),
            "gold_usd_per_ounce": _numeric(gold["Lần cuối"]),
        }
    )

    cpi = pd.read_csv(raw_dir / "vietnam_cpi_source.csv")
    outputs["vietnam_cpi.csv"] = pd.DataFrame(
        {
            "time": _parse_dates(cpi["Ngày Phát Hành"], "%m/%d/%Y"),
            "cpi_yoy_pct": _numeric(cpi["Thực tế"], percent=True),
        }
    )

    gdp = pd.read_csv(raw_dir / "vietnam_gdp_source.csv")
    gdp_year = pd.to_numeric(gdp["Year"], errors="coerce")
    gdp = gdp.loc[gdp_year.le(end_date.year - 1)].copy()
    # Annual GDP is considered observable only after a conservative six-month lag.
    outputs["vietnam_gdp.csv"] = pd.DataFrame(
        {
            "time": pd.to_datetime(
                pd.to_numeric(gdp["Year"], errors="coerce")
                .astype("Int64")
                .astype("string")
                + "-12-31",
                errors="coerce",
            ),
            "gdp_usd": pd.to_numeric(gdp["GDP_in_USD"], errors="coerce"),
        }
    )

    financial = pd.read_csv(raw_dir / "fpt_income_statement_source.csv")
    report_date = _quarter_end(financial["Năm"], financial["Kỳ"])
    outputs["fpt_fundamentals_quarterly.csv"] = pd.DataFrame(
        {
            "time": report_date,
            "fpt_net_revenue_vnd": _numeric(financial["Doanh thu thuần"]),
            "fpt_gross_profit_vnd": _numeric(financial["Lãi gộp"]),
            # Source interest expenses are signed negative: EBT - signed interest
            # expense = earnings before interest and tax under this definition.
            "fpt_ebit_vnd": _numeric(financial["LN trước thuế"])
            + _numeric(financial["Chi phí tiền lãi vay"]).abs(),
            "fpt_parent_net_profit_vnd": _numeric(
                financial["Lợi nhuận sau thuế của Cổ đông công ty mẹ (đồng)"]
            ),
        }
    )

    audit: dict[str, dict] = {}
    for filename, frame in outputs.items():
        frame = frame.dropna(subset=["time"]).copy()
        frame = frame.loc[frame["time"].le(end_date)]
        value_columns = [column for column in frame.columns if column != "time"]
        frame = frame.dropna(subset=value_columns, how="all")
        frame = (
            frame.sort_values("time")
            .drop_duplicates("time", keep="last")
            .reset_index(drop=True)
        )
        frame.to_csv(
            raw_dir / filename, index=False, date_format="%Y-%m-%d", lineterminator="\n"
        )
        audit[filename] = {
            "rows": int(len(frame)),
            "first_date": str(frame["time"].min().date()) if len(frame) else None,
            "last_date": str(frame["time"].max().date()) if len(frame) else None,
            "columns": list(frame.columns),
            "missing_values": {
                column: int(frame[column].isna().sum()) for column in frame.columns
            },
            "sha256": hashlib.sha256(
                (raw_dir / filename).read_bytes().replace(b"\r\n", b"\n")
            ).hexdigest(),
        }
    return audit


def release_aware_asof(
    trading_dates: pd.Series,
    observations: pd.DataFrame,
    *,
    date_column: str = "time",
    delay_days: int,
    value_columns: list[str] | None = None,
    max_age_days: int | None = None,
) -> pd.DataFrame:
    """Join only values whose conservative availability date is not in the future."""
    if date_column not in observations:
        raise ValueError(f"Thiếu cột ngày {date_column}")
    values = value_columns or [
        column for column in observations.columns if column != date_column
    ]
    left_dates = pd.Series(pd.to_datetime(trading_dates, errors="coerce"))
    left = pd.DataFrame({"date": left_dates.dt.normalize()})
    right = observations[[date_column, *values]].copy()
    right[date_column] = pd.to_datetime(
        right[date_column], errors="coerce"
    ).dt.normalize()
    right = right.dropna(subset=[date_column]).sort_values(date_column)
    right["available_date"] = right[date_column] + pd.to_timedelta(delay_days, unit="D")
    right = right.drop(columns=[date_column]).sort_values("available_date")
    right = right.drop_duplicates("available_date", keep="last")
    if delay_days < 0 or (max_age_days is not None and max_age_days < 0):
        raise ValueError("Availability delay and maximum age cannot be negative")
    return pd.merge_asof(
        left.sort_values("date"),
        right,
        left_on="date",
        right_on="available_date",
        direction="backward",
        allow_exact_matches=True,
        tolerance=pd.Timedelta(days=max_age_days) if max_age_days is not None else None,
    ).drop(columns=["available_date"])


def load_market_closes(raw_dir: Path = RAW_DIR) -> pd.DataFrame:
    """Read DNSE closes and apply dated CafeF corrections without overwriting the archive."""
    market = pd.read_csv(
        raw_dir / "vnindex_source.csv", usecols=["time", "close"], parse_dates=["time"]
    )
    corrections = raw_dir / "vnindex_close_corrections.csv"
    if corrections.exists():
        extra = pd.read_csv(
            corrections, usecols=["time", "close"], parse_dates=["time"]
        )
        if extra.time.duplicated().any():
            raise ValueError("Duplicate VN-Index correction dates")
        market = pd.concat(
            [market.loc[~market.time.isin(extra.time)], extra], ignore_index=True
        )
    if (
        market.time.isna().any()
        or market.time.duplicated().any()
        or not np.isfinite(market.close).all()
        or market.close.le(0).any()
    ):
        raise ValueError("Invalid VN-Index close observations")
    return market.sort_values("time").reset_index(drop=True)


def align_wdi_vintages(trading_dates: pd.Series, vintage_path: Path) -> pd.DataFrame:
    """Use the latest archived release, with a conservative next-month boundary."""
    vintages = pd.read_csv(vintage_path, dtype={"vintage": str})
    years = ["cpi_year", "gdp_year"]
    fields = ["vintage", "available_date", *years, *WDI_COLUMNS]
    if vintages.empty or not set(fields).issubset(vintages):
        raise ValueError("WDI vintage snapshots must include both indicators and release metadata")
    vintages = vintages[fields].copy()
    releases = pd.to_datetime(vintages["vintage"], format="%Y%m", errors="coerce")
    effective = pd.to_datetime(vintages["available_date"], format="%Y-%m-%d", errors="coerce")
    if (
        not vintages["vintage"].str.fullmatch(r"\d{6}").fillna(False).all()
        or releases.isna().any()
        or releases.duplicated().any()
        or not effective.eq(releases + pd.offsets.MonthBegin()).all()
    ):
        raise ValueError("WDI vintage availability must be the first day after its archive month")
    numeric = vintages[[*years, *WDI_COLUMNS]].apply(pd.to_numeric, errors="coerce")
    if (
        not np.isfinite(numeric.to_numpy(dtype=float)).all()
        or not numeric[years].mod(1).eq(0).all().all()
        or not numeric[years].lt(releases.dt.year, axis=0).all().all()
        or numeric["gdp_usd"].le(0).any()
    ):
        raise ValueError("WDI vintage values must be finite observations for completed years")
    vintages[[*years, *WDI_COLUMNS]] = numeric
    vintages["available_date"] = effective
    return pd.merge_asof(
        pd.DataFrame({"date": pd.to_datetime(trading_dates)}).sort_values("date"),
        vintages.sort_values("available_date"),
        left_on="date",
        right_on="available_date",
        direction="backward",
        tolerance=pd.Timedelta(days=550),
    ).drop(columns="date").rename(columns={
        "vintage": "wdi_vintage",
        "available_date": "wdi_available_date",
        "cpi_year": "wdi_cpi_year",
        "gdp_year": "wdi_gdp_year",
    })


def prepare_multisource_features(
    price_data: pd.DataFrame, raw_dir: Path = RAW_DIR, end: str = DEFAULT_END
) -> tuple[pd.DataFrame, dict]:
    """Create one point-in-time feature row per FPT session; never backfill."""
    data = price_data.copy()
    data["date"] = pd.to_datetime(data["time"], errors="coerce").dt.normalize()
    end_date = pd.Timestamp(end)
    data = (
        data.loc[data["date"].le(end_date)].sort_values("date").reset_index(drop=True)
    )
    source_audit: dict[str, dict] = {}
    vn = load_market_closes(raw_dir)
    vn = vn.loc[vn.time.le(pd.Timestamp(end))].copy()
    vn["vnindex_return_1d"] = np.log(vn.close / vn.close.shift(1))
    vn["vnindex_volatility_20d"] = vn.vnindex_return_1d.rolling(20).std(ddof=0)
    cols = MARKET_COLUMNS
    aligned_market = release_aware_asof(
        data.date,
        vn[["time", *cols]],
        delay_days=1,
        value_columns=cols,
        max_age_days=10,
    )
    for col in cols:
        data[col] = aligned_market[col].to_numpy()
    source_audit["vnindex"] = {
        "provider": "DNSE with verified CafeF close corrections",
        "raw_rows": len(vn),
        "first_date": str(vn.time.min().date()),
        "last_date": str(vn.time.max().date()),
        "availability_delay_calendar_days": 1,
    }
    for filename, (group, columns, delay, max_age) in ALIGNED_SOURCES.items():
        path = raw_dir / filename
        if not path.is_file():
            source_audit[group] = {"status": "missing", "file": filename}
            continue
        raw = pd.read_csv(path)
        selected = [column for column in columns if column in raw.columns]
        if raw.empty or "time" not in raw.columns or not selected:
            source_audit[group] = {
                "status": "empty_or_invalid",
                "file": filename,
                "rows": int(len(raw)),
            }
            continue
        for column in selected:
            raw[column] = pd.to_numeric(raw[column], errors="coerce")
        dates = pd.to_datetime(raw["time"], errors="coerce")
        if (
            dates.isna().any()
            or dates.duplicated().any()
            or not np.isfinite(raw[selected].to_numpy(dtype=float)).all()
            or raw[selected].le(0).any().any()
        ):
            raise ValueError(f"Invalid observations in {filename}")
        aligned = release_aware_asof(
            data["date"],
            raw,
            delay_days=delay,
            value_columns=selected,
            max_age_days=max_age,
        )
        for column in selected:
            data[column] = aligned[column].to_numpy()
        valid = data[selected].notna().any(axis=1)
        source_audit[group] = {
            "status": "aligned",
            "file": filename,
            "raw_rows": int(len(raw)),
            "selected_columns": selected,
            "availability_delay_calendar_days": int(delay),
            "maximum_age_after_availability_calendar_days": int(max_age),
            "first_available_session": (
                str(data.loc[valid, "date"].min().date()) if valid.any() else None
            ),
            "last_available_session": (
                str(data.loc[valid, "date"].max().date()) if valid.any() else None
            ),
            "missing_session_values": {
                column: int(data[column].isna().sum()) for column in selected
            },
        }
    if {"gold_usd_per_ounce", "usd_vnd_rate"}.issubset(data.columns):
        data["gold_vnd_per_ounce"] = data["gold_usd_per_ounce"] * data["usd_vnd_rate"]
    vintage_path = raw_dir / WDI_VINTAGES_FILE
    if vintage_path.is_file():
        wdi = align_wdi_vintages(data.date, vintage_path)
        data = pd.concat([data, wdi], axis=1)
        vintage_months = data.wdi_vintage.dropna()
        source_audit["wdi"] = {
            "file": WDI_VINTAGES_FILE,
            "provider": "World Bank WDI Archives, source 57",
            "availability": "First day following the archived vintage month",
            "maximum_age_calendar_days": 550,
            "used_archive_months": vintage_months.nunique(),
            "first_archive_month": vintage_months.min() if not vintage_months.empty else None,
            "last_archive_month": vintage_months.max() if not vintage_months.empty else None,
        }
    else:
        source_audit["wdi"] = {"status": "missing", "file": WDI_VINTAGES_FILE}
    audit = {
        "cutoff_date": end,
        "rows": int(len(data)),
        "date_start": str(data["date"].min().date()) if len(data) else None,
        "date_end": str(data["date"].max().date()) if len(data) else None,
        "no_backfill": True,
        "alignment": "backward as-of join; each value appears only after its availability date",
        "release_delays_calendar_days": {"daily_market_fx_gold": 1},
        "excluded_from_models": ["Unverified FPT filing history", "Latest-vintage CPI and GDP exports"],
        "model_supplemental_columns": MODEL_SUPPLEMENTAL_COLUMNS,
        "point_in_time_limitations": "WDI uses archived releases. Daily market prices use a date-only lag; intraday publication times and historical vendor revisions are not certified.",
        "source_audit": source_audit,
    }
    return data, audit


def run_from_cache(
    raw_dir: Path, output_path: Path, end: str = DEFAULT_END, trim_inputs: bool = False
) -> dict:
    """Align the frozen study inputs. Archive conversion is explicitly opt-in."""
    end = pd.Timestamp(end).strftime("%Y-%m-%d")
    archive_audit = {}
    if trim_inputs:
        if raw_dir.resolve() == RAW_DIR.resolve():
            raise ValueError("--trim-inputs requires --raw-dir pointing to a separate copy")
        archive_audit["input_rows_removed_by_cutoff_this_run"] = trim_source_exports(
            raw_dir, end
        )
        archive_audit["normalized_raw_sources"] = normalize_source_snapshots(raw_dir, end)
    filenames = ["vnindex_source.csv", *ALIGNED_SOURCES, WDI_VINTAGES_FILE]
    absent = [name for name in filenames if not (raw_dir / name).is_file()]
    if absent:
        raise FileNotFoundError(f"Missing study input snapshots: {absent}")
    wdi_lineage = raw_dir / WDI_LINEAGE_FILE
    if wdi_lineage.is_file():
        expected_hash = json.loads(wdi_lineage.read_text(encoding="utf-8"))["output"]["sha256_utf8_lf"]
        content = (raw_dir / WDI_VINTAGES_FILE).read_bytes().replace(b"\r\n", b"\n")
        if hashlib.sha256(content).hexdigest() != expected_hash:
            raise ValueError("WDI CSV does not match the archived snapshot in its lineage")
    filenames.extend(
        name
        for name in (
            "vnindex_close_corrections.csv",
            "vnindex_lineage.json",
            "study_2013_lineage.json",
            WDI_LINEAGE_FILE,
        )
        if (raw_dir / name).is_file()
    )
    prices = load_price_data(PRICE_PATH, end=end)
    expected_market_dates = prices.loc[prices.time.ge(STUDY_START), "time"]
    missing_market = expected_market_dates.loc[
        ~expected_market_dates.isin(load_market_closes(raw_dir).time)
    ]
    if not missing_market.empty:
        raise ValueError(
            f"VN-Index observations missing in the study window: {missing_market.dt.strftime('%Y-%m-%d').tolist()}"
        )
    aligned, audit = prepare_multisource_features(prices, raw_dir, end=end)
    missing_columns = sorted(set(MODEL_SUPPLEMENTAL_COLUMNS) - set(aligned.columns))
    if missing_columns:
        raise ValueError(f"Missing study features: {missing_columns}")
    missing = (
        aligned.loc[aligned.date.ge(STUDY_CONTEXT_START), MODEL_SUPPLEMENTAL_COLUMNS]
        .isna()
        .sum()
    )
    if missing.any():
        raise ValueError(
            f"Missing study values in the fixed comparison period: {missing[missing.gt(0)].to_dict()}"
        )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    aligned.to_csv(
        output_path, index=False, date_format="%Y-%m-%d", lineterminator="\n"
    )
    audit.update(archive_audit)
    audit["input_snapshots"] = {}
    for name in sorted(filenames):
        content = (raw_dir / name).read_bytes().replace(b"\r\n", b"\n")
        audit["input_snapshots"][name] = {
            "sha256": hashlib.sha256(content).hexdigest(),
            "bytes": len(content),
        }
    audit["study_context_start"] = STUDY_CONTEXT_START
    audit["output_file"] = (
        output_path.relative_to(ROOT).as_posix()
        if output_path.is_relative_to(ROOT)
        else str(output_path)
    )
    audit_path = (
        ROOT / "reports" / "supplemental_data_audit.json"
        if output_path.resolve() == DEFAULT_OUTPUT.resolve()
        else output_path.with_suffix(".audit.json")
    )
    audit_path.parent.mkdir(parents=True, exist_ok=True)
    audit_path.write_text(
        json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return audit


def main() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(
        description="Align frozen market data and archived World Bank releases by availability date."
    )
    parser.add_argument("--raw-dir", type=Path, default=RAW_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--end", default=DEFAULT_END)
    parser.add_argument(
        "--from-cache",
        action="store_true",
        help="Explicitly select the offline, reproducible snapshot workflow.",
    )
    parser.add_argument(
        "--trim-inputs",
        action="store_true",
        help="Trim and normalize historical exports in a separate --raw-dir copy.",
    )
    parser.add_argument(
        "--download-market",
        action="store_true",
        help="Download a VN-Index candidate to tmp/market_candidate or a separate --raw-dir.",
    )
    args = parser.parse_args()
    if args.download_market:
        if args.from_cache or args.trim_inputs:
            parser.error("--download-market is a separate operation")
        candidate_dir = (
            MARKET_CANDIDATE_DIR if args.raw_dir.resolve() == RAW_DIR else args.raw_dir
        )
        audit = download_vnindex(candidate_dir, end=args.end)
        print(json.dumps(audit, ensure_ascii=False, indent=2))
        return
    audit = run_from_cache(
        args.raw_dir, args.output, end=args.end, trim_inputs=args.trim_inputs
    )
    print(json.dumps(audit, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
