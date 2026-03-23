from __future__ import annotations

from pathlib import Path

import pytest

from golden.runner.scenarios import scenario_names
from golden.runner.validate import validate_scenario


@pytest.mark.parametrize("scenario_name", scenario_names())
def test_golden_regression_pack(tmp_path: Path, scenario_name: str) -> None:
    validate_scenario(scenario_name, temp_dir=tmp_path)
