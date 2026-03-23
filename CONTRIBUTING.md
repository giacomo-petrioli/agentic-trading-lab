# Contributing

Thanks for considering a contribution to Agentic Trading Lab.

ATL is an early-stage research framework. The most valuable contributions are the ones that make the framework more trustworthy, easier to understand, and safer to extend.

## Before You Start

- Read [README.md](README.md) for project scope and limitations.
- Read [docs/README.md](docs/README.md) for the documentation index.
- Read the canonical agent guidance under `skills/core/`.

## Project Posture

Please keep ATL aligned with its core intent:

- research framework, not trading hype
- robustness over headline backtest profit
- deterministic behavior over convenient hidden assumptions
- explicit limitations over implied realism

## Development Setup

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pip install -e .[dev]
```

## Recommended Workflow

1. Inspect the relevant module and the existing tests first.
2. Prefer the smallest coherent change that improves clarity or correctness.
3. Update docs when assumptions or contracts change.
4. Run the relevant tests before opening a pull request.

## Testing Expectations

At minimum, run:

```bash
python -m pytest -q
```

If your change affects execution, reporting, or metrics, review the golden scenarios as well:

```bash
python tests/golden/runner/validate.py
```

Do not regenerate golden outputs unless you intentionally changed the behavioral contract and reviewed the resulting diffs carefully.

## Pull Request Guidance

Good pull requests in ATL usually include:

- a clear statement of the problem being solved
- the design tradeoff chosen
- any output-contract or execution-model impact
- tests for the changed behavior
- documentation updates when behavior becomes clearer or stricter

## Areas Where Contributions Are Especially Helpful

- deterministic execution edge cases
- reporting and artifact consistency
- diagnostics quality
- documentation clarity
- synthetic test coverage
- strategy examples that remain simple and auditable

## What To Avoid

- adding flashy features without corresponding validation
- introducing hidden randomness
- over-claiming what a backtest proves
- treating MT5 as the core research engine instead of the data source
- loosening conservative assumptions without a strong reason
