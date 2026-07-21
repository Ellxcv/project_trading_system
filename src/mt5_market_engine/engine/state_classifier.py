from __future__ import annotations

from typing import Any

from ..config import EngineSettings


def classify_candidate_state(
    external: dict[str, Any],
    internal: dict[str, Any],
    momentum: dict[str, Any],
    trend_health: dict[str, Any],
    score: dict[str, Any],
    warning: dict[str, Any],
    confirmation: dict[str, Any],
    settings: EngineSettings,
) -> str:
    external_trend = external.get("trend", "UNCERTAIN")
    internal_trend = internal.get("trend", "UNCERTAIN")
    momentum_direction = momentum.get("direction", "NEUTRAL")
    total = float(score["total"])

    if external.get("transition_pending") == "BEARISH":
        return "TRANSITION_TO_BEARISH"
    if external.get("transition_pending") == "BULLISH":
        return "TRANSITION_TO_BULLISH"

    if external_trend == "BULLISH":
        if confirmation.get("transition_confirmed") and confirmation.get("direction") == "BEARISH":
            return "TRANSITION_TO_BEARISH"
        if total <= -settings.transition_entry_score and trend_health.get("status") == "FAILING":
            return "TRANSITION_TO_BEARISH"
        if internal_trend == "BEARISH" or momentum_direction == "BEARISH" or warning.get("active"):
            return "BULLISH_PULLBACK"
        return "BULLISH_CONTINUATION"

    if external_trend == "BEARISH":
        if confirmation.get("transition_confirmed") and confirmation.get("direction") == "BULLISH":
            return "TRANSITION_TO_BULLISH"
        if total >= settings.transition_entry_score and trend_health.get("status") == "FAILING":
            return "TRANSITION_TO_BULLISH"
        if internal_trend == "BULLISH" or momentum_direction == "BULLISH" or warning.get("active"):
            return "BEARISH_PULLBACK"
        return "BEARISH_CONTINUATION"

    efficiency = float(momentum.get("efficiency_ratio") or 0.0)
    if external_trend == "RANGE" and efficiency <= 0.25 and abs(total) < 2:
        return "RANGE"
    if internal_trend == "BEARISH" and total <= -2:
        return "TRANSITION_TO_BEARISH"
    if internal_trend == "BULLISH" and total >= 2:
        return "TRANSITION_TO_BULLISH"
    return "UNCERTAIN"
