from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
TESTS = ROOT / "tests"
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))

from golden.runner.scenarios import execute_scenario, expected_paths, scenario_names

FLOAT_TOLERANCE = 1e-9


def load_expected_summary(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def assert_summary_matches(expected: dict[str, Any], actual: dict[str, Any], tolerance: float = FLOAT_TOLERANCE) -> None:
    diffs: list[str] = []
    _compare_values(expected, actual, path="$", tolerance=tolerance, diffs=diffs)
    if diffs:
        raise AssertionError("Summary mismatch:\n" + "\n".join(diffs[:25]))


def assert_csv_matches(expected_path: Path, actual_path: Path, tolerance: float = FLOAT_TOLERANCE) -> None:
    expected = pd.read_csv(expected_path)
    actual = pd.read_csv(actual_path)
    if list(expected.columns) != list(actual.columns):
        raise AssertionError(
            f"CSV column mismatch for {expected_path.name}: expected {list(expected.columns)}, got {list(actual.columns)}"
        )
    diffs: list[str] = []
    _compare_values(
        expected.to_dict(orient="records"),
        actual.to_dict(orient="records"),
        path=f"${expected_path.name}",
        tolerance=tolerance,
        diffs=diffs,
    )
    if diffs:
        raise AssertionError(f"CSV mismatch for {expected_path.name}:\n" + "\n".join(diffs[:25]))


def validate_scenario(name: str, temp_dir: Path, tolerance: float = FLOAT_TOLERANCE) -> None:
    artifacts = execute_scenario(name)
    scenario_dir = temp_dir / name
    scenario_dir.mkdir(parents=True, exist_ok=True)
    summary_path = scenario_dir / "summary.json"
    trades_path = scenario_dir / "trades.csv"
    equity_path = scenario_dir / "equity.csv"

    summary_path.write_text(json.dumps(artifacts.summary, indent=2), encoding="utf-8")
    artifacts.trades.to_csv(trades_path, index=False)
    artifacts.equity.to_csv(equity_path, index=False)

    paths = expected_paths(name)
    assert_summary_matches(load_expected_summary(paths["summary"]), artifacts.summary, tolerance=tolerance)
    assert_csv_matches(paths["trades"], trades_path, tolerance=tolerance)
    assert_csv_matches(paths["equity"], equity_path, tolerance=tolerance)


def _compare_values(expected: Any, actual: Any, path: str, tolerance: float, diffs: list[str]) -> None:
    if isinstance(expected, dict) and isinstance(actual, dict):
        expected_keys = set(expected)
        actual_keys = set(actual)
        missing = sorted(expected_keys - actual_keys)
        extra = sorted(actual_keys - expected_keys)
        for key in missing:
            diffs.append(f"{path}.{key}: missing in actual output")
        for key in extra:
            diffs.append(f"{path}.{key}: unexpected key in actual output")
        for key in sorted(expected_keys & actual_keys):
            _compare_values(expected[key], actual[key], f"{path}.{key}", tolerance, diffs)
        return

    if isinstance(expected, list) and isinstance(actual, list):
        if len(expected) != len(actual):
            diffs.append(f"{path}: length mismatch expected {len(expected)} got {len(actual)}")
            return
        for index, (exp_item, act_item) in enumerate(zip(expected, actual)):
            _compare_values(exp_item, act_item, f"{path}[{index}]", tolerance, diffs)
        return

    if _both_nullish(expected, actual):
        return

    if _both_numeric(expected, actual):
        if not math.isclose(float(expected), float(actual), rel_tol=tolerance, abs_tol=tolerance):
            diffs.append(f"{path}: expected {expected!r} got {actual!r}")
        return

    if expected != actual:
        diffs.append(f"{path}: expected {expected!r} got {actual!r}")


def _both_numeric(left: Any, right: Any) -> bool:
    numeric_types = (int, float)
    return isinstance(left, numeric_types) and isinstance(right, numeric_types) and not isinstance(left, bool) and not isinstance(right, bool)


def _both_nullish(left: Any, right: Any) -> bool:
    if left is None and right is None:
        return True
    try:
        return pd.isna(left) and pd.isna(right)
    except TypeError:
        return False


def main() -> None:
    parser = argparse.ArgumentParser(description="Validate golden regression scenarios against expected artifacts.")
    parser.add_argument("--scenario", choices=scenario_names(), help="Validate one scenario only.")
    parser.add_argument("--tolerance", type=float, default=FLOAT_TOLERANCE)
    parser.add_argument("--temp-dir", type=Path, default=Path(".golden-validate"))
    args = parser.parse_args()

    names = [args.scenario] if args.scenario else scenario_names()
    for name in names:
        validate_scenario(name, temp_dir=args.temp_dir, tolerance=args.tolerance)
        print(f"validated {name}")


if __name__ == "__main__":
    main()
