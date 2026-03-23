# Documentation Index

ATL documentation is intentionally concise and aligned with the implemented system.

Recommended reading order:

1. [overview.md](overview.md) for the research loop
2. [architecture.md](architecture.md) for repository structure and separation of concerns
3. [execution-model.md](execution-model.md) for deterministic engine semantics and limits
4. [first-backtest.md](first-backtest.md) for the first runnable workflow
5. [walkforward.md](walkforward.md) for fixed-parameter rolling walk-forward analysis
6. [golden-tests.md](golden-tests.md) for the behavioral contract test pack

Key themes across the docs:

- ATL is a research framework, not a profitability claim
- MT5 is used as a data source, not the core research engine
- backtests are deterministic and conservative within a bar-based model
- outputs are designed to be machine-friendly for coding agents
- robustness and anti-overfitting checks are first-class, not optional extras
