# Evaluation Protocol

Always evaluate more than profit.

Minimum reporting dimensions:

- return and absolute profit
- drawdown
- Sharpe and Sortino
- win rate and trade count
- long/short decomposition
- exposure
- complexity
- fragility
- diagnosis messages

If a split is used, compare in-sample, validation, and test behavior explicitly.

If walk-forward analysis is used, review:

- percentage of profitable test windows
- percentage of profitable test windows after excluding low-trade partitions when available
- train-to-test degradation across windows
- variability of test returns
- trade sufficiency in each test partition
- whether the final partial dataset tail was excluded rather than truncated into a smaller window
- whether profits are concentrated in a small subset of windows
