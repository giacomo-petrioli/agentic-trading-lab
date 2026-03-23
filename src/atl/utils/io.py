from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any


def json_sanitize(payload: Any) -> Any:
    if isinstance(payload, dict):
        return {key: json_sanitize(value) for key, value in payload.items()}
    if isinstance(payload, list):
        return [json_sanitize(value) for value in payload]
    if isinstance(payload, tuple):
        return [json_sanitize(value) for value in payload]
    if isinstance(payload, float) and math.isnan(payload):
        return None
    return payload


def json_dumps(payload: Any, *, indent: int = 2) -> str:
    sanitized = json_sanitize(payload)
    return json.dumps(sanitized, indent=indent, sort_keys=False, allow_nan=False)


def write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json_dumps(payload, indent=2), encoding="utf-8")


def read_json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))
