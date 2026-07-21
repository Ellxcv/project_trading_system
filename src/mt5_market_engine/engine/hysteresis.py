from __future__ import annotations

from typing import Any

from ..config import EngineSettings
from ..features.common import clamp


def _eligible(candidate: str, current: str, score: float, settings: EngineSettings) -> bool:
    if candidate == "TRANSITION_TO_BEARISH":
        return score <= -settings.transition_entry_score
    if candidate == "TRANSITION_TO_BULLISH":
        return score >= settings.transition_entry_score
    if "BEARISH" in current and "BEARISH" not in candidate:
        return score >= -settings.transition_exit_score
    if "BULLISH" in current and "BULLISH" not in candidate:
        return score <= settings.transition_exit_score
    return True


def apply_hysteresis(
    candidate: str,
    score: float,
    last_closed_bar_time: str,
    previous: dict[str, Any] | None,
    settings: EngineSettings,
) -> tuple[dict[str, Any], dict[str, Any]]:
    if previous is not None:
        current_directional_state = str(previous.get("current_state", "UNCERTAIN"))
        if "BULLISH" in current_directional_state and candidate == "BEARISH_CONTINUATION":
            candidate = "TRANSITION_TO_BEARISH"
        elif "BEARISH" in current_directional_state and candidate == "BULLISH_CONTINUATION":
            candidate = "TRANSITION_TO_BULLISH"
    if previous is None:
        state = {
            "current_state": candidate,
            "candidate_state": None,
            "candidate_count": 0,
            "bars_in_state": 1,
            "last_closed_bar_time": last_closed_bar_time,
            "last_score": score,
        }
        output = {
            "previous": None,
            "current": candidate,
            "candidate": None,
            "candidate_persistence": 0,
            "bars_in_state": 1,
            "changed": True,
            "change_reason": "INITIALIZED",
        }
        return output, state

    current = str(previous.get("current_state", "UNCERTAIN"))
    new_bar = previous.get("last_closed_bar_time") != last_closed_bar_time
    bars_in_state = int(previous.get("bars_in_state", 1)) + (1 if new_bar else 0)
    pending = previous.get("candidate_state")
    pending_count = int(previous.get("candidate_count", 0))
    changed = False
    reason = "STATE_HELD"
    previous_current = current

    if candidate == current:
        pending = None
        pending_count = 0
    elif _eligible(candidate, current, score, settings):
        if pending != candidate:
            pending = candidate
            pending_count = 1 if new_bar else 0
        elif new_bar:
            pending_count += 1
        required = (
            settings.transition_persistence_bars
            if candidate.startswith("TRANSITION_")
            else settings.recovery_persistence_bars
        )
        if pending_count >= required:
            current = candidate
            bars_in_state = 1
            pending = None
            pending_count = 0
            changed = True
            reason = f"PERSISTED_{required}_CLOSED_BARS"
    else:
        pending = None
        pending_count = 0
        reason = "HYSTERESIS_THRESHOLD_NOT_MET"

    confidence = clamp(
        0.35 + min(abs(score), 10.0) / 10.0 * 0.45 + min(bars_in_state, 5) / 5 * 0.20, 0.0, 0.95
    )
    state = {
        "current_state": current,
        "candidate_state": pending,
        "candidate_count": pending_count,
        "bars_in_state": bars_in_state,
        "last_closed_bar_time": last_closed_bar_time,
        "last_score": score,
    }
    output = {
        "previous": previous_current,
        "current": current,
        "candidate": pending,
        "candidate_persistence": pending_count,
        "bars_in_state": bars_in_state,
        "changed": changed,
        "change_reason": reason,
        "confidence": confidence,
    }
    return output, state
