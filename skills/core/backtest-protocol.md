# Backtest Protocol

Canonical rules:

- MT5 is a data source in ATL, not the core backtest engine.
- Signals are generated on bar close.
- Signal-driven entries and exits fill on next bar open.
- Stop loss and take profit are evaluated intrabar.
- If both SL and TP are touched in the same bar, use the adverse-first rule.
- Costs must be applied explicitly.
- Bar-based results must be interpreted conservatively.
- Runs must be reproducible from strategy code, cached data, and saved config snapshot.

Each run should save:

- dataset identity
- strategy name
- parameters
- execution assumptions
- split assumptions
- artifact paths
