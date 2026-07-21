from __future__ import annotations

from typing import Any

from ..config import FeatureSettings
from .common import safe_ratio
from .volatility import calculate_atr_series


def _efficiency_ratio(candles: list[dict[str, Any]], lookback: int) -> float:
    window = candles[-(lookback + 1) :]
    if len(window) < 2:
        return 0.0
    closes = [float(candle["close"]) for candle in window]
    net_change = abs(closes[-1] - closes[0])
    total_movement = sum(abs(current - previous) for previous, current in zip(closes, closes[1:]))
    return safe_ratio(net_change, total_movement)


def _displacements(
    candles: list[dict[str, Any]], atr_series: list[float | None], settings: FeatureSettings
) -> tuple[int, int, list[dict[str, Any]]]:
    bullish = 0
    bearish = 0
    events: list[dict[str, Any]] = []
    start = max(0, len(candles) - settings.displacement_window)
    for index in range(start, len(candles)):
        candle = candles[index]
        atr = atr_series[index]
        candle_range = float(candle["high"]) - float(candle["low"])
        if atr is None or atr <= 0 or candle_range <= 0:
            continue
        open_price = float(candle["open"])
        close = float(candle["close"])
        low = float(candle["low"])
        body_ratio = abs(close - open_price) / candle_range
        range_atr = candle_range / atr
        close_location = (close - low) / candle_range
        direction = None
        if (
            close > open_price
            and body_ratio >= settings.displacement_body_ratio
            and range_atr >= settings.displacement_atr_ratio
            and close_location >= 0.75
        ):
            bullish += 1
            direction = "BULLISH"
        elif (
            close < open_price
            and body_ratio >= settings.displacement_body_ratio
            and range_atr >= settings.displacement_atr_ratio
            and close_location <= 0.25
        ):
            bearish += 1
            direction = "BEARISH"
        if direction:
            events.append(
                {
                    "direction": direction,
                    "timestamp_utc": candle["timestamp_utc"],
                    "body_to_range": body_ratio,
                    "range_atr": range_atr,
                    "close_location": close_location,
                }
            )
    return bullish, bearish, events


def calculate_momentum(
    candles: list[dict[str, Any]], tick_summary: dict[str, Any], settings: FeatureSettings
) -> dict[str, Any]:
    required = max(settings.momentum_lookback * 2 + 1, settings.atr_period + 1)
    if len(candles) < required:
        return {"direction": "NEUTRAL", "strength": "UNKNOWN", "reason": "insufficient_data"}

    atr_series = calculate_atr_series(candles, settings.atr_period)
    current_atr = next((value for value in reversed(atr_series) if value is not None), None)
    if current_atr is None or current_atr <= 0:
        return {"direction": "NEUTRAL", "strength": "UNKNOWN", "reason": "atr_unavailable"}

    lookback = settings.momentum_lookback
    closes = [float(candle["close"]) for candle in candles]
    velocity = (closes[-1] - closes[-1 - lookback]) / current_atr
    previous_velocity = (closes[-1 - lookback] - closes[-1 - 2 * lookback]) / current_atr
    acceleration = velocity - previous_velocity
    efficiency = _efficiency_ratio(candles, settings.efficiency_lookback)
    bullish_displacement, bearish_displacement, events = _displacements(
        candles, atr_series, settings
    )
    tick_imbalance = float(tick_summary.get("tick_imbalance") or 0.0)

    closed_evidence_score = velocity + 0.35 * (bullish_displacement - bearish_displacement)
    evidence_score = closed_evidence_score + 0.25 * tick_imbalance
    if closed_evidence_score >= 0.30:
        closed_direction = "BULLISH"
    elif closed_evidence_score <= -0.30:
        closed_direction = "BEARISH"
    else:
        closed_direction = "NEUTRAL"
    if evidence_score >= 0.30:
        direction = "BULLISH"
    elif evidence_score <= -0.30:
        direction = "BEARISH"
    else:
        direction = "NEUTRAL"

    strong = (
        abs(velocity) >= settings.velocity_strong_atr
        or max(bullish_displacement, bearish_displacement) >= 2
    )
    strength = "STRONG" if strong and direction != "NEUTRAL" else "MODERATE"
    if direction == "NEUTRAL":
        strength = "WEAK"

    recent_normalized_changes: list[float] = []
    for index in range(max(1, len(candles) - 5), len(candles)):
        atr = atr_series[index]
        if atr:
            recent_normalized_changes.append((closes[index] - closes[index - 1]) / atr)

    return {
        "direction": direction,
        "closed_candle_direction": closed_direction,
        "strength": strength,
        "velocity_atr": velocity,
        "lookback_bars": lookback,
        "previous_velocity_atr": previous_velocity,
        "acceleration": acceleration,
        "efficiency_ratio": efficiency,
        "bullish_displacement_count": bullish_displacement,
        "bearish_displacement_count": bearish_displacement,
        "displacement_events": events,
        "tick_imbalance": tick_imbalance,
        "recent_normalized_changes": recent_normalized_changes,
        "evidence_score": evidence_score,
        "closed_candle_evidence_score": closed_evidence_score,
    }
