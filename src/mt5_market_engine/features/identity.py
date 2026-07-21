from __future__ import annotations

from datetime import timedelta, timezone
from typing import Any

from .common import parse_time


def _session_name(hour: int) -> str:
    in_asia = 0 <= hour < 9
    in_london = 7 <= hour < 16
    in_new_york = 12 <= hour < 21
    if in_london and in_new_york:
        return "LONDON_NEW_YORK_OVERLAP"
    if in_asia and in_london:
        return "ASIA_LONDON_OVERLAP"
    if in_new_york:
        return "NEW_YORK"
    if in_london:
        return "LONDON"
    if in_asia:
        return "ASIA"
    return "OFF_SESSION"


def build_market_identity(
    snapshot: dict[str, Any], volatility: dict[str, Any], broker_offset_minutes: int
) -> dict[str, Any]:
    meta = snapshot["meta"]
    collected_at = parse_time(meta["collected_at_utc"])
    tick = snapshot.get("current_tick", {})
    summary = snapshot.get("tick_summary", {})
    spread = float(tick.get("spread_price") or 0.0)
    average_spread = float(summary.get("average_spread_price") or spread or 0.0)
    spread_ratio = spread / average_spread if average_spread else None
    if spread_ratio is None:
        spread_condition = "UNKNOWN"
    elif spread_ratio <= 1.25:
        spread_condition = "NORMAL"
    elif spread_ratio <= 2.0:
        spread_condition = "ELEVATED"
    else:
        spread_condition = "HIGH"

    offset = broker_offset_minutes
    broker_zone = timezone(timedelta(minutes=offset))
    broker_time_value = meta.get("collected_at_server")
    broker_time = (
        parse_time(broker_time_value).isoformat()
        if broker_time_value
        else collected_at.astimezone(broker_zone).isoformat()
    )

    daily = snapshot.get("candles", {}).get("D1", {})
    closed_daily = daily.get("closed_candles", [])
    forming_daily = daily.get("forming_candle")
    previous_day = closed_daily[-1] if closed_daily else None
    return {
        "symbol": meta.get("symbol"),
        "broker": meta.get("company"),
        "server": meta.get("server"),
        "terminal": meta.get("terminal_name"),
        "collected_at_utc": collected_at.isoformat(),
        "broker_time": broker_time,
        "broker_utc_offset_minutes": offset,
        "session_utc": _session_name(collected_at.hour),
        "volatility_regime": volatility.get("regime"),
        "spread_condition": spread_condition,
        "spread_vs_tick_average": spread_ratio,
        "data_quality": "VALID",
        "daily_open": float(forming_daily["open"]) if forming_daily else None,
        "previous_day_high": float(previous_day["high"]) if previous_day else None,
        "previous_day_low": float(previous_day["low"]) if previous_day else None,
    }
