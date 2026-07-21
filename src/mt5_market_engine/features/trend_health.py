from __future__ import annotations

from typing import Any


def _leg_sizes(swings: list[dict[str, Any]], direction: str) -> tuple[list[float], list[float]]:
    impulses: list[float] = []
    pullbacks: list[float] = []
    for first, second in zip(swings, swings[1:]):
        change = float(second["price"]) - float(first["price"])
        if direction == "BULLISH":
            if first["kind"] == "LOW" and second["kind"] == "HIGH":
                impulses.append(abs(change))
            elif first["kind"] == "HIGH" and second["kind"] == "LOW":
                pullbacks.append(abs(change))
        elif direction == "BEARISH":
            if first["kind"] == "HIGH" and second["kind"] == "LOW":
                impulses.append(abs(change))
            elif first["kind"] == "LOW" and second["kind"] == "HIGH":
                pullbacks.append(abs(change))
    return impulses, pullbacks


def analyze_trend_health(
    external: dict[str, Any], internal: dict[str, Any], momentum: dict[str, Any]
) -> dict[str, Any]:
    trend = external.get("trend", "UNCERTAIN")
    swings = external.get("recent_swings", [])
    impulses, pullbacks = _leg_sizes(swings, trend)
    impulse_weakening = len(impulses) >= 2 and impulses[-1] < impulses[-2] * 0.80
    pullback_deepening = len(pullbacks) >= 2 and pullbacks[-1] > pullbacks[-2] * 1.20

    highs = [swing for swing in swings if swing["kind"] == "HIGH"]
    lows = [swing for swing in swings if swing["kind"] == "LOW"]
    failed_continuation = False
    if trend == "BULLISH" and len(highs) >= 2:
        failed_continuation = highs[-1]["price"] <= highs[-2]["price"]
    elif trend == "BEARISH" and len(lows) >= 2:
        failed_continuation = lows[-1]["price"] >= lows[-2]["price"]

    opposing_internal = (trend == "BULLISH" and internal.get("trend") == "BEARISH") or (
        trend == "BEARISH" and internal.get("trend") == "BULLISH"
    )
    opposing_momentum = (trend == "BULLISH" and momentum.get("direction") == "BEARISH") or (
        trend == "BEARISH" and momentum.get("direction") == "BULLISH"
    )
    breakout_failed = external.get("retest_status") == "FAILED_BREAKOUT"
    protected_threatened = external.get("protected_status") in {
        "WATCH",
        "THREATENED",
        "DEFENSIVE",
        "BROKEN",
    }

    flags = {
        "impulse_weakening": impulse_weakening,
        "pullback_deepening": pullback_deepening,
        "failed_continuation": failed_continuation,
        "opposing_internal_structure": opposing_internal,
        "opposing_momentum": opposing_momentum,
        "failed_breakout": breakout_failed,
        "protected_swing_threatened": protected_threatened,
        "protected_swing_broken": bool(external.get("protected_broken")),
    }
    pressure_count = sum(flags.values())
    if flags["protected_swing_broken"] or pressure_count >= 5:
        status = "FAILING"
        reversal_risk = "HIGH"
    elif pressure_count >= 2:
        status = "WEAKENING"
        reversal_risk = "ELEVATED"
    elif trend in {"BULLISH", "BEARISH"}:
        status = "HEALTHY"
        reversal_risk = "NORMAL"
    else:
        status = "UNCERTAIN"
        reversal_risk = "UNKNOWN"
    return {
        "trend": trend,
        "status": status,
        "reversal_risk": reversal_risk,
        "pressure_count": pressure_count,
        "flags": flags,
        "previous_impulse": impulses[-2] if len(impulses) >= 2 else None,
        "current_impulse": impulses[-1] if impulses else None,
        "previous_pullback": pullbacks[-2] if len(pullbacks) >= 2 else None,
        "current_pullback": pullbacks[-1] if pullbacks else None,
    }
