# Walk-Forward Analysis

Walk-forward analysis in ATL is a deterministic temporal robustness workflow built on top of the existing backtest engine.

It does not optimize parameters.
It evaluates whether one fixed strategy configuration stays coherent across repeated time windows.

## Current Scope

The current implementation supports:

- rolling contiguous windows
- fixed parameters only
- bar-count window lengths
- deterministic ordered window generation

The current implementation does not support:

- brute-force optimization
- Bayesian or genetic search
- anchored or expanding windows
- portfolio-level walk-forward analysis

## Exact Window Semantics

Walk-forward windows are generated in bar counts, not calendar months.

Given:

- `train_bars`
- `validation_bars`
- `test_bars`
- `step_bars`

ATL creates rolling windows with these rules:

- `train` covers `[train_start, train_end)`
- `validation` starts exactly at `train_end`
- `test` starts exactly at `validation_end`
- `step_bars` advances the next window from the previous `train_start`
- windows are emitted in deterministic ascending order
- ATL never truncates the final window
- if a full `train + validation + test` triplet does not fit, the trailing bars are left unused

This means `step_bars` can be:

- smaller than `test_bars`, which creates more overlap between successive windows
- larger than `test_bars`, while still overlapping overall if the full triplet span is larger than the step

If the dataset is shorter than one full `train + validation + test` window, ATL raises an error instead of inventing a partial analysis.

## Partition Execution

Each partition is run through the same backtest engine and execution model used by normal backtests.

That means:

- signals are still generated on bar close
- signal-based fills still happen on the next bar open
- spread, slippage, and commission are applied in exactly the same way
- the same conservative stop-gap and same-bar SL/TP rules apply
- malformed data still raises
- missing bars are still allowed but reported through dataset quality

Walk-forward changes the temporal partitioning only.
It does not relax execution assumptions.

## Why This Is Better Than One Split

A single split can hide regime dependence.

Walk-forward makes it easier to see:

- repeated train-to-test degradation
- windows with too few trades
- instability in test returns
- profits concentrated in a small subset of windows
- inconsistent long/short behavior through time

## CLI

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

## Output Artifacts

Walk-forward runs create:

- `walkforward_summary.json`
- `walkforward_windows.json`
- `manifest.json`

The summary includes:

- dataset info
- walk-forward config
- walk-forward semantics
- execution assumptions
- strategy parameters
- structural complexity
- aggregated metrics
- per-window metrics
- diagnosis and structured findings

The dedicated windows artifact repeats the run metadata plus the ordered window list so agents can inspect partitions without parsing the full summary contract.

## How To Interpret Results Conservatively

Walk-forward improves rigor, but it does not prove that a strategy is safe, tradable, or durable in live markets.

Be cautious when:

- there are fewer than three windows
- many test windows have too few trades
- train returns are repeatedly stronger than test returns
- test-window returns change sign often
- one or two windows dominate total positive test profit
- profitable windows disappear after excluding low-trade partitions

Low-trade windows should be treated as weak evidence even when they are profitable.
They can still be informative, but they should not carry the same weight as windows with a healthier trade count.

Coding agents should treat unstable test-window behavior as a reason to simplify the strategy or question regime dependence before adding more filters.

## What Walk-Forward Does Not Prove

Walk-forward in ATL does not prove:

- intrabar realism beyond ATL's bar model
- robustness to parameter re-selection, because this version uses fixed parameters only
- cash, margin, or portfolio realism
- stability under live execution frictions beyond the configured spread, slippage, and commission assumptions

It is a stricter temporal check than a single split, not a guarantee of future performance.

See [execution-model.md](execution-model.md) for the backtest assumptions inherited by every partition and [the docs index](README.md) for navigation.
