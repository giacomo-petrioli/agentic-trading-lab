from __future__ import annotations

import json

import pandas as pd
from typer.testing import CliRunner

from atl.cli.main import app
from atl.data.cache import CacheKey, ParquetDataCache
from atl.utils.paths import ensure_project_dirs


def test_cli_run_backtest_smoke(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("ATL_BASE_DIR", str(tmp_path))
    ensure_project_dirs()

    frame = pd.DataFrame(
        {
            "timestamp": pd.date_range("2024-01-01", periods=250, freq="5min", tz="UTC"),
            "open": [100 + i * 0.05 for i in range(250)],
            "high": [100.3 + i * 0.05 for i in range(250)],
            "low": [99.7 + i * 0.05 for i in range(250)],
            "close": [100 + i * 0.05 + (0.15 if i % 10 == 0 else -0.05) for i in range(250)],
            "volume": [100 + i for i in range(250)],
        }
    )

    ParquetDataCache().write(
        CacheKey(symbol="XAUUSD", timeframe="M5", start="2024-01-01", end="2024-01-02"),
        frame,
        metadata={"source": "test"},
    )

    runner = CliRunner()
    result = runner.invoke(
        app,
        [
            "run-backtest",
            "--strategy",
            "sma_rsi_trend",
            "--symbol",
            "XAUUSD",
            "--timeframe",
            "M5",
            "--start",
            "2024-01-01",
            "--end",
            "2024-01-02",
            "--no-write-trades-csv",
            "--no-write-equity-csv",
        ],
    )

    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload["strategy_name"] == "sma_rsi_trend"
    assert "metrics" in payload
    assert "robustness" in payload
    assert "diagnosis_details" in payload
    assert payload["execution"]["signal_fill"] == "next_bar_open"


def test_cli_run_walkforward_smoke(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("ATL_BASE_DIR", str(tmp_path))
    ensure_project_dirs()

    frame = pd.DataFrame(
        {
            "timestamp": pd.date_range("2024-01-01", periods=240, freq="5min", tz="UTC"),
            "open": [100 + i * 0.03 for i in range(240)],
            "high": [100.2 + i * 0.03 for i in range(240)],
            "low": [99.8 + i * 0.03 for i in range(240)],
            "close": [100 + i * 0.03 + (0.08 if i % 7 == 0 else -0.02) for i in range(240)],
            "volume": [100 + i for i in range(240)],
        }
    )

    ParquetDataCache().write(
        CacheKey(symbol="XAUUSD", timeframe="M5", start="2024-01-01", end="2024-01-03"),
        frame,
        metadata={"source": "test"},
    )

    runner = CliRunner()
    result = runner.invoke(
        app,
        [
            "run-walkforward",
            "--strategy",
            "sma_rsi_trend",
            "--symbol",
            "XAUUSD",
            "--timeframe",
            "M5",
            "--start",
            "2024-01-01",
            "--end",
            "2024-01-03",
            "--train-bars",
            "60",
            "--validation-bars",
            "20",
            "--test-bars",
            "20",
            "--step-bars",
            "20",
        ],
    )

    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert payload["analysis_type"] == "walkforward"
    assert "aggregated_metrics" in payload
    assert "windows" in payload
    assert "diagnosis_details" in payload
    assert payload["walkforward_config"]["semantics"]["partial_final_window_policy"] == "reject"
