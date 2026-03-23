from __future__ import annotations

TIMEFRAME_TO_MINUTES: dict[str, int] = {
    "M1": 1,
    "M5": 5,
    "M15": 15,
    "M30": 30,
    "H1": 60,
    "H4": 240,
    "D1": 1440,
}


def timeframe_to_minutes(timeframe: str) -> int:
    try:
        return TIMEFRAME_TO_MINUTES[timeframe.upper()]
    except KeyError as exc:
        supported = ", ".join(sorted(TIMEFRAME_TO_MINUTES))
        raise ValueError(f"Unsupported timeframe '{timeframe}'. Supported: {supported}") from exc
