# Architecture

ATL separates the research loop into explicit layers:

- `mt5/`: external market data source adapter
- `data/`: normalization, cache keys, Parquet persistence, data-quality checks
- `strategies/`: strategy interface plus reusable primitives
- `execution/`: explicit execution protocol and fill conventions
- `backtest/`: deterministic bar simulator and runtime validation
- `evaluation/`: performance, expectancy, drawdown, and split metrics
- `robustness/`: nearby-parameter perturbation checks, fragility summaries, and walk-forward analysis
- `diagnostics/`: structured findings plus message summaries
- `reporting/`: stable JSON/CSV artifacts
- `cli/`: user and agent entrypoints

Design intent:

- MT5 remains a market data source, not the core research engine
- data acquisition remains separate from research execution
- execution assumptions are centralized and inspectable
- diagnostics consume metrics and robustness outputs instead of re-deriving them ad hoc
- reporting is a contract layer, not an afterthought

This separation is intentional so coding agents can modify one layer with limited collateral risk while preserving reproducibility.

See [the project README](../README.md) for the public project overview and [the docs index](README.md) for navigation.
