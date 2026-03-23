from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4


def make_run_id(prefix: str = "run") -> str:
    ts = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    return f"{prefix}_{ts}_{uuid4().hex[:8]}"
