"""Checks for return diagnostics and date-matched branch comparisons."""

from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from diagnostics import _test_diagnostics
from metrics import evaluate_returns


def test_log_return_r2_uses_returns_instead_of_price_levels():
    actual = np.array([-0.01, 0.0, 0.02])
    forecast = np.array([0.01, 0.0, 0.01])
    close = np.array([90.0, 110.0, 150.0])
    frame = pd.DataFrame(dict(current_close=close, next_close=close * np.exp(actual), next_log_return=actual))
    result = evaluate_returns(frame, forecast)
    assert result["log_return_r2"] == pytest.approx(-1 / 14)
    assert result["r2"] > 0.99


def test_test_diagnostics_require_matching_target_dates_and_labels(tmp_path):
    rows = pd.DataFrame(
        dict(
            config_id=["n1", "n2"],
            date=["2025-09-29", "2025-09-29"],
            target_date=["2025-09-30", "2025-10-01"],
            current_close=[82.0, 82.0],
            actual_close=[83.0, 83.0],
            actual_log_return=[0.01, 0.01],
        )
    )
    rows.to_csv(tmp_path / "test_predictions.csv", index=False)
    plan = {"branch_pairs": {"ridge": ["n1", "n2"]}, "boundaries": {"test_rows": 1}}
    with pytest.raises(AssertionError, match="target_date"):
        _test_diagnostics(plan, tmp_path, tmp_path)
