# First Backtest

ATL uses MetaTrader 5 as a data source only.
The backtest engine itself runs independently on cached OHLCV data.

## 1. Install dependencies

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pip install -e .
```

## 2. Fetch data from MetaTrader 5

```bash
python -m atl fetch-data --symbol XAUUSD --timeframe M5 --start 2023-01-01 --end 2023-06-01
```

This stores:

- a Parquet dataset in `data/cache/`
- a JSON metadata sidecar in `data/cache/`

## 3. Run a sample strategy

```bash
python -m atl run-backtest ^
  --strategy breakout_session ^
  --symbol XAUUSD ^
  --timeframe M5 ^
  --start 2023-01-01 ^
  --end 2023-06-01 ^
  --param lookback=30 ^
  --param atr_multiplier=2.5 ^
  --param reward_multiple=2.0 ^
  --split 0.6,0.2,0.2
```

## 4. Inspect outputs

Each run creates `experiments/runs/<run_id>/` with:

- `manifest.json`
- `summary.json`
- `trades.csv` when enabled
- `equity.csv` when enabled
- `robustness.json`

`summary.json` is the primary machine-readable artifact for agent iteration.

Important fields to inspect first:

- `dataset.quality`: bar count and missing-bar gap summary
- `execution`: explicit modeling assumptions and engine stats
- `metrics`: performance, drawdown, expectancy, and trade concentration
- `complexity`: structural complexity score plus component counts
- `robustness`: fragility score plus parameter-by-parameter sensitivity
- `diagnosis` and `diagnosis_details`: human-readable and structured findings

Treat the output as research evidence, not as a profitability guarantee.
Review [execution-model.md](execution-model.md) before trusting strong results from sparse or bar-sensitive strategies.
