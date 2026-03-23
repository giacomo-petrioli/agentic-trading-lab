# Golden Scenario Regression Tests

Golden tests are a permanent behavioral contract for ATL.

Unlike ordinary unit tests, these scenarios store fixed expected artifacts:

- `summary.json`
- `trades.csv`
- `equity.csv`

Each golden scenario uses deterministic synthetic OHLCV data plus a fixed strategy configuration. Future code changes must continue to reproduce those artifacts within a very small numeric tolerance, or the regression test fails.

## Why They Exist

Golden tests protect against silent behavioral drift in:

- execution semantics
- cost modeling
- stop/target handling
- reporting contracts
- metrics and diagnosis generation

They are especially useful for a backtesting engine because small implementation changes can alter results without causing ordinary tests to fail.

## Layout

- `tests/golden/scenarios/`: checked-in scenario configs
- `tests/golden/expected/`: checked-in expected artifacts
- `tests/golden/runner/generate.py`: explicit manual regeneration
- `tests/golden/runner/validate.py`: manual validation helper
- `tests/test_golden_regression.py`: pytest contract test

## Updating Golden Outputs Safely

Do not regenerate golden outputs casually.

Only regenerate when:

- you intentionally changed engine behavior
- you intentionally changed output schema or metric definitions
- you reviewed and accepted the resulting contract change

Manual regeneration command:

```bash
python tests/golden/runner/generate.py --yes-i-understand-this-overwrites-golden
```

Regenerate a single scenario:

```bash
python tests/golden/runner/generate.py --scenario trend_up --yes-i-understand-this-overwrites-golden
```

## Validating Manually

```bash
python tests/golden/runner/validate.py
```

## Safety Rules

- pytest does not regenerate expected outputs
- regeneration requires an explicit overwrite flag
- tests fail on JSON or CSV mismatches
- numeric comparisons use a tight tolerance only for numeric fields
- non-numeric fields must match exactly

If a golden test fails, treat that as a contract break until proven otherwise.

See [the docs index](README.md) for related documentation and [the project README](../README.md) for the public project overview.
