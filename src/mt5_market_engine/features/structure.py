from __future__ import annotations

from typing import Any

from ..config import FeatureSettings, StructureSettings
from .swings import detect_confirmed_swings
from .volatility import calculate_atr_series


def _trend_from_swings(swings: list[dict[str, Any]], buffer: float) -> str:
    highs = [swing for swing in swings if swing["kind"] == "HIGH"]
    lows = [swing for swing in swings if swing["kind"] == "LOW"]
    if len(highs) < 2 or len(lows) < 2:
        return "UNCERTAIN"
    higher_high = highs[-1]["price"] > highs[-2]["price"] + buffer
    higher_low = lows[-1]["price"] > lows[-2]["price"] + buffer
    lower_high = highs[-1]["price"] < highs[-2]["price"] - buffer
    lower_low = lows[-1]["price"] < lows[-2]["price"] - buffer
    if higher_high and higher_low:
        return "BULLISH"
    if lower_high and lower_low:
        return "BEARISH"
    return "RANGE"


def _latest_break(
    candles: list[dict[str, Any]], swings: list[dict[str, Any]], buffer: float, trend: str
) -> dict[str, Any] | None:
    events: list[dict[str, Any]] = []
    for index in range(1, len(candles)):
        previous_close = float(candles[index - 1]["close"])
        current_close = float(candles[index]["close"])
        eligible = [swing for swing in swings if swing["confirmed_at_index"] < index]
        prior_highs = [swing for swing in eligible if swing["kind"] == "HIGH"]
        prior_lows = [swing for swing in eligible if swing["kind"] == "LOW"]
        if prior_highs:
            level = prior_highs[-1]["price"]
            if previous_close <= level + buffer and current_close > level + buffer:
                events.append(
                    {
                        "direction": "BULLISH",
                        "type": "CHOCH" if trend == "BEARISH" else "BOS",
                        "level": level,
                        "bar_index": index,
                        "timestamp_utc": candles[index]["timestamp_utc"],
                    }
                )
        if prior_lows:
            level = prior_lows[-1]["price"]
            if previous_close >= level - buffer and current_close < level - buffer:
                events.append(
                    {
                        "direction": "BEARISH",
                        "type": "CHOCH" if trend == "BULLISH" else "BOS",
                        "level": level,
                        "bar_index": index,
                        "timestamp_utc": candles[index]["timestamp_utc"],
                    }
                )
    return events[-1] if events else None


def _retest_status(
    candles: list[dict[str, Any]], event: dict[str, Any] | None, buffer: float
) -> str:
    if event is None:
        return "NONE"
    bars = candles[event["bar_index"] + 1 :]
    if not bars:
        return "PENDING"
    level = float(event["level"])
    if event["direction"] == "BULLISH":
        if any(float(bar["close"]) < level - buffer for bar in bars):
            return "FAILED_BREAKOUT"
        if any(float(bar["low"]) <= level + buffer and float(bar["close"]) > level for bar in bars):
            return "HELD"
    else:
        if any(float(bar["close"]) > level + buffer for bar in bars):
            return "FAILED_BREAKOUT"
        if any(
            float(bar["high"]) >= level - buffer and float(bar["close"]) < level for bar in bars
        ):
            return "HELD"
    return "NOT_RETESTED"


def analyze_structure(
    candles: list[dict[str, Any]],
    feature_settings: FeatureSettings,
    structure_settings: StructureSettings,
) -> dict[str, Any]:
    atr_series = calculate_atr_series(candles, feature_settings.atr_period)
    current_atr = next((value for value in reversed(atr_series) if value is not None), None)
    if not candles or current_atr is None:
        return {"trend": "UNCERTAIN", "swings": [], "last_event": None}
    swings = detect_confirmed_swings(candles, atr_series, structure_settings)
    buffer = current_atr * structure_settings.break_buffer_atr
    trend = _trend_from_swings(swings, buffer)
    event = _latest_break(candles, swings, buffer, trend)
    highs = [swing for swing in swings if swing["kind"] == "HIGH"]
    lows = [swing for swing in swings if swing["kind"] == "LOW"]

    protected_low = lows[-1]["price"] if trend == "BULLISH" and lows else None
    protected_high = highs[-1]["price"] if trend == "BEARISH" and highs else None
    current_price = float(candles[-1]["close"])
    distance_atr = None
    protected_status = "NOT_APPLICABLE"
    protected_broken = False
    if protected_low is not None:
        distance_atr = (current_price - protected_low) / current_atr
        protected_broken = current_price < protected_low - buffer
    elif protected_high is not None:
        distance_atr = (protected_high - current_price) / current_atr
        protected_broken = current_price > protected_high + buffer
    if distance_atr is not None:
        if protected_broken:
            protected_status = "BROKEN"
        elif distance_atr < 0.5:
            protected_status = "DEFENSIVE"
        elif distance_atr <= structure_settings.protected_warning_atr:
            protected_status = "THREATENED"
        elif distance_atr <= 2.0:
            protected_status = "WATCH"
        else:
            protected_status = "SAFE"

    last_pivot = swings[-1] if swings else None
    current_leg = "UNCERTAIN"
    if last_pivot is not None:
        if current_price > float(last_pivot["price"]):
            current_leg = "BULLISH"
        elif current_price < float(last_pivot["price"]):
            current_leg = "BEARISH"

    return {
        "trend": trend,
        "current_leg": current_leg,
        "atr": current_atr,
        "last_swing_high": highs[-1] if highs else None,
        "previous_swing_high": highs[-2] if len(highs) >= 2 else None,
        "last_swing_low": lows[-1] if lows else None,
        "previous_swing_low": lows[-2] if len(lows) >= 2 else None,
        "protected_low": protected_low,
        "protected_high": protected_high,
        "distance_to_protected_atr": distance_atr,
        "protected_status": protected_status,
        "protected_broken": protected_broken,
        "last_event": event,
        "retest_status": _retest_status(candles, event, buffer),
        "swing_count": len(swings),
        "recent_swings": swings[-12:],
    }
