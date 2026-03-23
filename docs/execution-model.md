# Execution Model

ATL uses a deterministic, conservative bar model intended for research, not broker-grade path reconstruction.

## Data assumptions

- OHLCV input is treated as bar-level market data on a single declared timeframe.
- Required columns are `timestamp`, `open`, `high`, `low`, `close`, `volume`.
- Timestamps must be UTC-compatible, strictly increasing, and unique.
- Prices must be strictly positive and internally consistent:
  - `high >= max(open, close)`
  - `low <= min(open, close)`
- Timestamp spacing smaller than the declared timeframe is rejected as malformed data.
- Missing bars are allowed, but they are not imputed. ATL reports gap counts and estimated missing bars in the run summary.

## Signal timing

- Strategies observe completed bars only.
- Signals produced from bar `t` are eligible to act only on bar `t+1`.
- Entry signals fill on the next bar open.
- Signal-based exits also fill on the next bar open.
- The final bar cannot open a new position because there is no next open.

## Protective orders

- Stop loss and take profit become active immediately after the next-bar-open entry fill.
- Protective orders can therefore trigger inside the same bar as the entry.
- If both stop and target are touched during the same bar, ATL assumes the adverse outcome happened first.

## Gap conventions

ATL is intentionally conservative around gaps:

- If price gaps through a stop, the exit fills at the adverse open.
- If price gaps through a take profit, the exit fills at the target price rather than a better gap open.
- If a signal-based market exit is scheduled, it executes at the next open before any later intrabar path is considered.

## Price basis and costs

- Input OHLC prices are treated as bar prices before execution costs.
- Spread is applied symmetrically around the observed price.
- Slippage is applied in the adverse direction on every fill.
- Commission is charged on both entry and exit per traded unit.
- Reported `gross_pnl` includes the effect of spread and slippage because those affect fill prices.
- Reported `net_pnl` additionally subtracts explicit commissions.

## Position model

- ATL currently supports a single open position at a time.
- Long and short trading are both supported.
- Default sizing is `equity_fraction`, where quantity equals `equity * size_fraction / entry_price`.
- The engine is mark-to-market and does not model cash reservation, margin calls, partial fills, or portfolio interactions.

## What this model does not claim

ATL does not claim:

- tick-accurate order sequencing
- realistic intrabar path reconstruction
- broker-specific stop execution rules
- portfolio cash accounting
- latency-sensitive execution realism

Those limits are deliberate and should be treated as model assumptions, not hidden realism.

## Sanity Checks

Results should make you suspicious when:

- a strategy has very few trades but impressive profit
- profits are concentrated in one or two trades
- results flip sharply after adding realistic spread, slippage, or commission
- edge exists only on one side without an explicit regime rationale
- nearby parameter changes collapse performance
- drawdown is large relative to total return

Interpret ATL conservatively:

- bar-level stop/target behavior is a convention, not recovered tick truth
- gaps are modeled conservatively, but still at bar resolution
- smooth equity curves from sparse trades do not imply robustness
- missing bars can distort session, breakout, and holding-period logic

What ATL still does not model:

- intrabar event ordering beyond the documented conservative rules
- broker-specific order queue behavior
- partial fills, rejections, or latency
- funding, borrow, financing, or portfolio capital interactions

See [walkforward.md](walkforward.md) for the temporal robustness workflow and [the docs index](README.md) for navigation.
