# Agentic Trading Lab

Agentic Trading Lab (`atl`) is an experimental, agent-native algorithmic trading research framework for deterministic evaluation of trading strategies on cached market data.

ATL exists to help coding agents and human researchers iterate on strategies without turning the research engine itself into a black box. MetaTrader 5 is used as a market data source, not as the core research or execution engine.

Status: early-stage research framework.

What makes ATL different:

- MT5 is used only for OHLCV ingestion and local caching.
- Backtests run on a deterministic bar-based engine with explicit execution assumptions.
- Runs emit structured JSON and optional CSV artifacts designed for coding-agent workflows.
- Strategy evaluation includes complexity scoring, fragility scoring, diagnostics, walk-forward analysis, and golden regression tests.
- The repository includes canonical instruction files for coding agents under `skills/core/`.

ATL is built for research and evaluation workflows. It does not promise profitability, trading performance, or broker-grade execution realism.

## Why ATL Exists

Many trading codebases are optimized for either discretionary experimentation or opaque profit chasing.

ATL is designed for a different loop:

1. fetch or reuse cached market data
2. run a reproducible backtest with explicit assumptions
3. inspect machine-friendly outputs
4. evaluate robustness, complexity, and fragility
5. diagnose weaknesses before modifying strategy logic
6. validate temporal behavior with walk-forward analysis

The emphasis is on trustworthy research infrastructure, not backtest theater.

## Core Principles

- Robustness over raw profit
- Reproducibility from config + cached data + strategy code
- Deterministic execution assumptions
- Agent-native repository structure and outputs
- Explicit anti-overfitting checks
- Honest documentation of bar-based limitations

## Key Features

- MT5 OHLCV ingestion with local Parquet cache and JSON metadata
- Deterministic single-position long/short backtesting
- Explicit spread, slippage, commission, stop-loss, and take-profit handling
- Structured JSON summaries plus optional `trades.csv` and `equity.csv`
- Strategy complexity scoring and nearby-parameter fragility analysis
- Diagnostics with structured findings for coding agents
- Fixed-parameter rolling walk-forward analysis
- Golden scenario regression tests that lock engine behavior over time

## Architecture Overview

ATL separates the research loop into explicit layers:

- `src/atl/mt5`: external market data source adapter
- `src/atl/data`: normalization, cache persistence, and data-quality checks
- `src/atl/strategies`: strategy interface, primitives, and examples
- `src/atl/execution`: documented fill conventions and execution assumptions
- `src/atl/backtest`: deterministic bar-based simulation engine
- `src/atl/evaluation`: performance, expectancy, drawdown, and split metrics
- `src/atl/robustness`: fragility checks and walk-forward analysis
- `src/atl/diagnostics`: structured findings and message summaries
- `src/atl/reporting`: stable JSON/CSV contracts
- `src/atl/cli`: user and agent entrypoints
- `skills/core`: canonical instructions for coding agents

See [docs/README.md](docs/README.md) for the documentation index.

## Quickstart

### 1. Install

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pip install -e .
```

### 2. Fetch cached data from MetaTrader 5

This requires a local MetaTrader 5 installation and the `MetaTrader5` Python package.

```bash
python -m atl fetch-data --symbol XAUUSD --timeframe M5 --start 2023-01-01 --end 2023-06-01
```

### 3. Run a first backtest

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

Artifacts are written under `experiments/runs/<run_id>/`.

### 4. Run walk-forward analysis

```bash
python -m atl run-walkforward ^
  --strategy sma_rsi_trend ^
  --symbol XAUUSD ^
  --timeframe M5 ^
  --start 2023-01-01 ^
  --end 2023-12-31 ^
  --train-bars 500 ^
  --validation-bars 100 ^
  --test-bars 100 ^
  --step-bars 100
```

Walk-forward lengths are bar counts, not calendar units. ATL uses rolling windows only in the current implementation and rejects partial final windows instead of truncating them.

## First Backtest Example

A standard run produces:

- `manifest.json`
- `summary.json`
- `trades.csv` when enabled
- `equity.csv` when enabled
- `robustness.json` when fragility analysis is run

`summary.json` is the primary machine-readable artifact for downstream agent workflows. It separates dataset metadata, execution assumptions, parameters, metrics, complexity, robustness, diagnosis, and artifact paths.

See [docs/first-backtest.md](docs/first-backtest.md) for the first runnable workflow.

## Deterministic Execution Model

ATL uses a deterministic, conservative bar model:

- signals are computed on completed bars only
- signal-based entries and exits fill on the next bar open
- stop-loss and take-profit become active immediately after entry
- same-bar stop/target collisions use an adverse-first rule
- stop gaps fill at the adverse open
- take-profit gaps fill at the target price
- spread, slippage, and commission are applied explicitly
- malformed data raises
- missing bars are allowed but reported, not imputed

See [docs/execution-model.md](docs/execution-model.md) for the full contract and sanity-check guidance.

## Walk-Forward Workflow

ATL includes a fixed-parameter rolling walk-forward workflow for temporal robustness checks.

It is intended to answer questions like:

- does the strategy degrade materially from train to test across repeated windows?
- are test results concentrated in a small subset of windows?
- are there too many low-trade partitions to trust the result?
- does the strategy behave inconsistently across time?

It is not a parameter optimizer and it does not prove future profitability.

See [docs/walkforward.md](docs/walkforward.md) for exact window semantics and reporting details.

## Golden Regression Tests

ATL includes a golden scenario regression pack that stores fixed expected artifacts for canonical synthetic scenarios.

These tests exist to catch silent behavioral drift in:

- execution semantics
- stop/target behavior
- cost modeling
- metrics
- reporting contracts

They are not ordinary smoke tests. They are a long-term behavioral contract for the engine.

See [docs/golden-tests.md](docs/golden-tests.md) for the workflow and regeneration rules.

## Agent-Native Design

ATL is intentionally structured so coding agents can work safely:

- canonical project instructions live under `skills/core/`
- outputs are machine-friendly and stable
- diagnostics are structured, not only prose
- the backtest engine is independent from the MT5 ingestion layer
- tests include behavioral and golden-regression protection

Wrapper files such as [AGENTS.md](AGENTS.md), [CLAUDE.md](CLAUDE.md), [.github/copilot-instructions.md](.github/copilot-instructions.md), and [.cursor/rules/00-global.mdc](.cursor/rules/00-global.mdc) point back to the canonical instruction set.

## Limitations

ATL is intentionally narrow in its current public-release scope:

- bar-based simulation only
- single-position model only
- no portfolio accounting
- no train-window parameter optimization
- no anchored walk-forward mode
- no live trading or broker execution
- no ML pipeline or hyperparameter search

Bar-based backtests should always be interpreted conservatively. Strong historical results do not imply tradability or profitability.

## Roadmap

Near-term priorities are tracked in [ROADMAP.md](ROADMAP.md). Current themes include:

- improved synthetic and contract testing
- more rigorous research diagnostics
- carefully scoped data and execution extensions
- additional strategy examples and documentation polish

## Contributing

Contributions are welcome, especially around reproducibility, diagnostics, testing, and documentation quality.

Start with [CONTRIBUTING.md](CONTRIBUTING.md), then review the canonical guidance in `skills/core/`.

When contributing, please preserve ATL's core posture:

- research framework, not trading hype
- explicit assumptions over implied realism
- robustness over headline profit

## Safety Positioning

ATL is a research framework for strategy evaluation.

- It does not provide financial advice.
- It does not guarantee profitable trading outcomes.
- MT5 is a data source in ATL, not the core research engine.
- The execution model is deterministic and conservative, but still bar-based.
- Users should review costs, data gaps, low trade counts, and robustness outputs before trusting results.

## License

ATL is released under the [MIT License](LICENSE).
