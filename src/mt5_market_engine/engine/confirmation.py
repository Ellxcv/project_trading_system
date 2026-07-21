from __future__ import annotations

from typing import Any

from ..config import EngineSettings


def detect_confirmation(
    warning: dict[str, Any],
    external: dict[str, Any],
    internal: dict[str, Any],
    momentum: dict[str, Any],
    directional_score: dict[str, Any],
    settings: EngineSettings,
) -> dict[str, Any]:
    direction = warning.get("direction")
    if not warning.get("active") or direction not in {"BULLISH", "BEARISH"}:
        return {
            "transition_confirmed": False,
            "direction": None,
            "action": "NO_TRANSITION",
            "checks": {},
            "reasons": [],
        }

    event = internal.get("last_event") or {}
    structure_break = event.get("direction") == direction
    sequential_reversal_bos = (
        structure_break and event.get("type") == "BOS" and bool(event.get("reversal_confirmation"))
    )
    retest_held = internal.get("retest_status") == "HELD"
    momentum_aligned = momentum.get("closed_candle_direction") == direction
    changes = momentum.get("recent_normalized_changes", [])
    if direction == "BULLISH":
        persistent_bars = sum(float(change) > 0 for change in changes[-3:])
        score_aligned = (
            float(directional_score["closed_candle_total"]) >= settings.transition_entry_score
        )
    else:
        persistent_bars = sum(float(change) < 0 for change in changes[-3:])
        score_aligned = (
            float(directional_score["closed_candle_total"]) <= -settings.transition_entry_score
        )
    momentum_persistent = persistent_bars >= settings.confirmation_momentum_bars

    checks = {
        "internal_structure_break": structure_break,
        "sequential_reversal_bos": sequential_reversal_bos,
        "momentum_aligned": momentum_aligned,
        "momentum_persistent": momentum_persistent,
        "retest_held": retest_held,
        "directional_score_threshold": score_aligned,
    }
    required_checks = (
        structure_break,
        sequential_reversal_bos,
        momentum_aligned,
        momentum_persistent,
        score_aligned,
    )
    confirmed = all(required_checks)
    reasons = [name for name, passed in checks.items() if passed]
    if confirmed:
        action = "ALLOW_BUY_SETUP" if direction == "BULLISH" else "ALLOW_SELL_SETUP"
    else:
        action = (
            "WAIT_FOR_BULLISH_CONFIRMATION"
            if direction == "BULLISH"
            else "WAIT_FOR_BEARISH_CONFIRMATION"
        )
    return {
        "transition_confirmed": confirmed,
        "direction": direction,
        "action": action,
        "checks": checks,
        "reasons": reasons,
    }
