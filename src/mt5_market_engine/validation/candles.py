from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from ..mt5.timeframes import TIMEFRAME_SECONDS


def validate_candle_set(timeframe: str, data: dict[str, Any], collected_at: datetime) -> list[str]:
    errors: list[str] = []
    closed = data.get("closed_candles")
    if not isinstance(closed, list) or not closed:
        return [f"candles.{timeframe}.closed_candles is empty"]

    timestamps: list[datetime] = []
    for index, candle in enumerate(closed):
        prefix = f"candles.{timeframe}.closed_candles[{index}]"
        timestamp = candle.get("timestamp_utc")
        if not isinstance(timestamp, datetime) or timestamp.tzinfo is None:
            errors.append(f"{prefix}.timestamp_utc must be timezone-aware")
        else:
            timestamps.append(timestamp)
        try:
            open_price = float(candle["open"])
            high = float(candle["high"])
            low = float(candle["low"])
            close = float(candle["close"])
            if high < max(open_price, close) or low > min(open_price, close) or high < low:
                errors.append(f"{prefix} has contradictory OHLC values")
            for field in ("tick_volume", "real_volume", "spread"):
                if float(candle.get(field, 0)) < 0:
                    errors.append(f"{prefix}.{field} cannot be negative")
        except (KeyError, TypeError, ValueError):
            errors.append(f"{prefix} has missing or non-numeric OHLC values")

    if timestamps != sorted(timestamps):
        errors.append(f"candles.{timeframe} is not ordered oldest to newest")
    if len(timestamps) != len(set(timestamps)):
        errors.append(f"candles.{timeframe} contains duplicate timestamps")
    duration = timedelta(seconds=TIMEFRAME_SECONDS[timeframe])
    tolerance = timedelta(seconds=2)
    for index, timestamp in enumerate(timestamps):
        if timestamp + duration > collected_at + tolerance:
            errors.append(
                f"candles.{timeframe}.closed_candles[{index}] closes after collection time"
            )

    forming = data.get("forming_candle")
    if forming is not None:
        timestamp = forming.get("timestamp_utc")
        if not isinstance(timestamp, datetime) or timestamp.tzinfo is None:
            errors.append(f"candles.{timeframe}.forming_candle timestamp must be timezone-aware")
        else:
            if timestamp > collected_at + tolerance:
                errors.append(f"candles.{timeframe}.forming_candle starts in the future")
            if timestamp + duration <= collected_at:
                errors.append(f"candles.{timeframe}.forming_candle is already closed")
    return errors
