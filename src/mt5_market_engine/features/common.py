from __future__ import annotations

from datetime import datetime
from typing import Any


def closed_candles(snapshot: dict[str, Any], timeframe: str) -> list[dict[str, Any]]:
    candles = snapshot.get("candles", {}).get(timeframe, {}).get("closed_candles", [])
    if not isinstance(candles, list):
        return []
    return candles


def parse_time(value: datetime | str) -> datetime:
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def candle_time(candle: dict[str, Any]) -> datetime:
    return parse_time(candle["timestamp_utc"])


def safe_ratio(numerator: float, denominator: float, default: float = 0.0) -> float:
    return numerator / denominator if denominator else default


def clamp(value: float, lower: float, upper: float) -> float:
    return max(lower, min(upper, value))
