from __future__ import annotations

from typing import Any

from ..features.common import clamp


def _trend_value(trend: str) -> float:
    return {"BULLISH": 1.0, "BEARISH": -1.0}.get(trend, 0.0)


def calculate_directional_score(
    context_structure: dict[str, Any],
    external: dict[str, Any],
    internal: dict[str, Any],
    momentum: dict[str, Any],
    trend_health: dict[str, Any],
    identity: dict[str, Any],
) -> dict[str, Any]:
    external_value = _trend_value(external.get("trend", "UNCERTAIN")) * 1.5
    context_value = _trend_value(context_structure.get("trend", "UNCERTAIN")) * 0.5
    external_score = external_value + context_value
    if external_value and context_value and external_value * context_value < 0:
        external_score = external_value * 0.75

    internal_score = _trend_value(internal.get("trend", "UNCERTAIN")) * 2.0
    velocity = float(momentum.get("velocity_atr") or 0.0)
    displacement_delta = float(momentum.get("bullish_displacement_count", 0)) - float(
        momentum.get("bearish_displacement_count", 0)
    )
    momentum_score = clamp(velocity + displacement_delta * 0.35, -2.0, 2.0)

    external_trend = external.get("trend")
    health_status = trend_health.get("status")
    trend_health_score = 0.0
    if external_trend in {"BULLISH", "BEARISH"}:
        direction = _trend_value(external_trend)
        if health_status == "HEALTHY":
            trend_health_score = direction * 1.5
        elif health_status == "WEAKENING":
            trend_health_score = direction * -1.0
        elif health_status == "FAILING":
            trend_health_score = direction * -2.0

    location_score = 0.0
    protected_status = external.get("protected_status")
    if protected_status in {"THREATENED", "DEFENSIVE", "BROKEN"}:
        location_score = -_trend_value(external_trend) * (
            1.0 if protected_status != "BROKEN" else 1.5
        )
    location_score = clamp(location_score, -1.5, 1.5)

    tick_score = clamp(float(momentum.get("tick_imbalance") or 0.0) * 2.0, -1.0, 1.0)
    contributions = {
        "external_structure": external_score,
        "internal_structure": internal_score,
        "current_momentum": momentum_score,
        "trend_health": trend_health_score,
        "market_location": location_score,
        "tick_pressure": tick_score,
    }
    raw_total = sum(contributions.values())
    closed_candle_total = sum(
        value for name, value in contributions.items() if name != "tick_pressure"
    )
    total = clamp(raw_total, -10.0, 10.0)
    if total >= 5:
        classification = "STRONG_BULLISH_PRESSURE"
    elif total >= 2:
        classification = "WEAK_BULLISH_PRESSURE"
    elif total > -2:
        classification = "NEUTRAL_TRANSITION"
    elif total > -5:
        classification = "WEAK_BEARISH_PRESSURE"
    else:
        classification = "STRONG_BEARISH_PRESSURE"
    return {
        "total": total,
        "raw_total": raw_total,
        "closed_candle_total": clamp(closed_candle_total, -10.0, 10.0),
        "classification": classification,
        "contributions": contributions,
    }
