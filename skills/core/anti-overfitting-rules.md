# Anti-Overfitting Rules

- Do not accept high profit with very low trade count as strong evidence.
- Penalize strategies with many stacked filters and tunable parameters.
- Prefer stability under nearby parameter changes, not just one attractive setting.
- Inspect per-parameter fragility instead of relying only on an aggregate score.
- Treat sharp out-of-sample degradation as a primary warning.
- Treat weak walk-forward test windows as stronger evidence than one attractive in-sample segment.
- Do not treat walk-forward as proof if many windows have too few trades.
- Report fragility even when headline metrics look attractive.
- Be skeptical when profits are concentrated in a small number of trades.
- Be skeptical when walk-forward profits are concentrated in a small number of windows.
- Treat acceptable win rate with weak or negative expectancy as a warning sign.
- Do not expand strategy complexity without a measurable robustness reason.
