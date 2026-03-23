# Overview

Agentic Trading Lab is built for iterative strategy research by coding agents.

It is a research framework, not a promise of profitable trading.
MetaTrader 5 is used as a data source in ATL, not as the core backtesting engine.

The intended loop is:

1. Fetch or reuse cached OHLCV data.
2. Run a deterministic backtest on a named strategy with explicit parameters.
3. Emit stable machine-readable outputs.
4. Score robustness, complexity, and fragility.
5. Diagnose weaknesses before changing code or parameters.

The framework is intentionally modular so agents can work safely in one layer at a time.

See [the docs index](README.md) for the rest of the documentation.
