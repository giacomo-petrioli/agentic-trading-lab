# Output Contracts

Summary JSON is the primary machine-readable artifact.

Required top-level keys:

- `schema_version`
- `run_id`
- `strategy_name`
- `dataset`
- `execution`
- `parameters`
- `metrics`
- `complexity`
- `robustness`
- `diagnosis`
- `diagnosis_details`
- `artifacts`

Walk-forward summary keys:

- `analysis_type`
- `walkforward_config`
- `aggregated_metrics`
- `windows`
- `diagnosis`
- `diagnosis_details`

Walk-forward windows artifact keys:

- `analysis_type`
- `artifact_type`
- `run_id`
- `strategy_name`
- `dataset`
- `walkforward_config`
- `execution`
- `window_count`
- `windows`
- `artifacts`

Optional artifacts:

- `trades_csv`
- `equity_csv`
- `robustness_json`
- `walkforward_summary_json`
- `walkforward_windows_json`

Expected section meanings:

- `dataset`: symbol, timeframe, requested range, cache paths, and data-quality summary
- `execution`: explicit cost assumptions and deterministic execution conventions
- `walkforward_config`: requested bar-count lengths plus explicit rolling-window semantics
- `complexity`: structural score plus component counts
- `robustness`: fragility score plus parameter sensitivity details
- `aggregated_metrics`: walk-forward temporal summary when applicable
- `windows`: ordered per-window partitions and metrics when applicable
- `diagnosis`: message strings
- `diagnosis_details`: structured findings for agents

Contract changes should remain backward-compatible where possible, but the implementation is the source of truth.
