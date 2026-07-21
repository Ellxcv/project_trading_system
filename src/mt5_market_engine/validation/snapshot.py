from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from ..models import MarketSnapshot
from .candles import validate_candle_set


def validate_snapshot(
    snapshot: MarketSnapshot | dict[str, Any], expected_symbol: str | None = None
) -> list[str]:
    if isinstance(snapshot, MarketSnapshot):
        data = snapshot.to_dict()
    else:
        data = snapshot
    errors: list[str] = []
    meta = data.get("meta", {})
    collected_at = meta.get("collected_at_utc")
    if not isinstance(collected_at, datetime) or collected_at.tzinfo is None:
        errors.append("meta.collected_at_utc must be a timezone-aware datetime")
        return errors
    symbol = meta.get("symbol")
    if not symbol:
        errors.append("meta.symbol is required")
    if expected_symbol and symbol != expected_symbol:
        errors.append(f"snapshot symbol {symbol!r} does not match {expected_symbol!r}")
    collected_at_server = meta.get("collected_at_server")
    if not isinstance(collected_at_server, datetime) or collected_at_server.tzinfo is None:
        errors.append("meta.collected_at_server must be a timezone-aware datetime")

    tick = data.get("current_tick", {})
    try:
        bid = float(tick["bid"])
        ask = float(tick["ask"])
        if ask < bid:
            errors.append("current_tick.ask cannot be below bid")
        if float(tick.get("spread_price", ask - bid)) < 0:
            errors.append("current_tick spread cannot be negative")
        tick_time = tick.get("time_utc")
        if not isinstance(tick_time, datetime) or tick_time.tzinfo is None:
            errors.append("current_tick.time_utc must be timezone-aware")
        elif tick_time > collected_at + timedelta(seconds=30):
            errors.append("current_tick.time_utc is in the future; verify broker UTC offset")
    except (KeyError, TypeError, ValueError):
        errors.append("current_tick must contain numeric bid and ask")

    candles = data.get("candles")
    if not isinstance(candles, dict) or not candles:
        errors.append("candles must contain at least one timeframe")
    else:
        for timeframe, candle_set in candles.items():
            if timeframe not in ("D1", "H4", "H1", "M15", "M5", "M1"):
                errors.append(f"unsupported timeframe in snapshot: {timeframe}")
                continue
            errors.extend(validate_candle_set(timeframe, candle_set, collected_at))
    return errors
