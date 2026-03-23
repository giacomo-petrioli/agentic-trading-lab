from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TESTS = ROOT / "tests"
SRC = ROOT / "src"
for path in (TESTS, SRC):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

from atl.utils.io import json_dumps
from golden.runner.scenarios import execute_scenario, expected_paths, scenario_names


WARNING = (
    "This script overwrites checked-in golden artifacts. "
    "Run it only when you intentionally accept a behavioral contract change."
)


def generate_scenario(name: str) -> None:
    artifacts = execute_scenario(name)
    paths = expected_paths(name)
    paths["base"].mkdir(parents=True, exist_ok=True)
    paths["summary"].write_text(json_dumps(artifacts.summary), encoding="utf-8")
    artifacts.trades.to_csv(paths["trades"], index=False)
    artifacts.equity.to_csv(paths["equity"], index=False)


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate checked-in golden scenario artifacts.")
    parser.add_argument("--scenario", choices=scenario_names(), help="Generate one scenario only.")
    parser.add_argument(
        "--yes-i-understand-this-overwrites-golden",
        action="store_true",
        help="Required explicit acknowledgement before overwriting expected outputs.",
    )
    args = parser.parse_args()

    if not args.yes_i_understand_this_overwrites_golden:
        raise SystemExit(f"{WARNING} Re-run with --yes-i-understand-this-overwrites-golden.")

    names = [args.scenario] if args.scenario else scenario_names()
    for name in names:
        generate_scenario(name)
        print(f"generated {name}")


if __name__ == "__main__":
    main()
