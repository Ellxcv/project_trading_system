from __future__ import annotations

from typing import Any

from ..config import EngineSettings


def detect_early_warning(
    external: dict[str, Any],
    internal: dict[str, Any],
    short_term: dict[str, Any],
    momentum: dict[str, Any],
    trend_health: dict[str, Any],
    directional_score: dict[str, Any],
    settings: EngineSettings,
) -> dict[str, Any]:
    external_trend = external.get("trend")
    bearish_reasons: list[str] = []
    bullish_reasons: list[str] = []

    if internal.get("trend") == "BEARISH":
        bearish_reasons.append("internal structure bearish")
    elif internal.get("trend") == "BULLISH":
        bullish_reasons.append("internal structure bullish")
    if momentum.get("direction") == "BEARISH":
        bearish_reasons.append(
            f"actual momentum bearish ({float(momentum.get('velocity_atr') or 0.0):.2f} ATR)"
        )
    elif momentum.get("direction") == "BULLISH":
        bullish_reasons.append(
            f"actual momentum bullish ({float(momentum.get('velocity_atr') or 0.0):.2f} ATR)"
        )
    if momentum.get("bearish_displacement_count", 0) >= 2:
        bearish_reasons.append("repeated bearish displacement")
    if momentum.get("bullish_displacement_count", 0) >= 2:
        bullish_reasons.append("repeated bullish displacement")

    # M5 structure and M5 momentum are separate evidence derived from the same candles.
    # Contribute at most one structural reason so an M5 trend and its break event cannot
    # independently satisfy the warning pressure threshold.
    short_term_event = short_term.get("last_event") or {}
    short_term_latest = short_term.get("latest_event") or {}
    event = (
        short_term_latest
        if short_term_latest.get("type") in {"CHOCH", "BOS", "SWEEP"}
        else short_term_event
    )
    short_term_direction = None
    short_term_reason = None
    event_direction = event.get("direction")
    if event_direction in {"BULLISH", "BEARISH"} and event.get("type") in {"CHOCH", "BOS"}:
        short_term_direction = event_direction
        event_name = str(event["type"]).lower()
        short_term_reason = f"short-term {event_direction.lower()} {event_name} confirmed"
    elif event_direction in {"BULLISH", "BEARISH"} and event.get("type") == "SWEEP":
        short_term_direction = event_direction
        short_term_reason = f"short-term {event_direction.lower()} liquidity sweep"
    elif short_term.get("trend") in {"BULLISH", "BEARISH"}:
        short_term_direction = short_term["trend"]
        short_term_reason = f"short-term structure {short_term_direction.lower()}"
    if short_term_direction == "BEARISH" and short_term_reason:
        bearish_reasons.append(short_term_reason)
    elif short_term_direction == "BULLISH" and short_term_reason:
        bullish_reasons.append(short_term_reason)

    internal_break = internal.get("last_event") or {}
    if internal_break.get("type") == "CHOCH":
        if internal_break.get("direction") == "BEARISH":
            bearish_reasons.append("internal bearish CHOCH confirmed on close")
        elif internal_break.get("direction") == "BULLISH":
            bullish_reasons.append("internal bullish CHOCH confirmed on close")
    latest_internal_event = internal.get("latest_event") or {}
    if latest_internal_event.get("type") == "SWEEP":
        if latest_internal_event.get("direction") == "BEARISH":
            bearish_reasons.append("internal bearish liquidity sweep")
        elif latest_internal_event.get("direction") == "BULLISH":
            bullish_reasons.append("internal bullish liquidity sweep")
    if trend_health.get("status") in {"WEAKENING", "FAILING"}:
        if external_trend == "BULLISH":
            bearish_reasons.append(f"bullish trend {trend_health['status'].lower()}")
        elif external_trend == "BEARISH":
            bullish_reasons.append(f"bearish trend {trend_health['status'].lower()}")
    if external.get("protected_status") in {"THREATENED", "DEFENSIVE", "BROKEN"}:
        if external_trend == "BULLISH":
            bearish_reasons.append(f"protected low {external['protected_status'].lower()}")
        elif external_trend == "BEARISH":
            bullish_reasons.append(f"protected high {external['protected_status'].lower()}")

    total = float(directional_score["total"])
    direction = None
    reasons: list[str] = []
    if external_trend == "BULLISH" and len(bearish_reasons) >= settings.warning_pressure_count:
        direction, reasons = "BEARISH", bearish_reasons
    elif external_trend == "BEARISH" and len(bullish_reasons) >= settings.warning_pressure_count:
        direction, reasons = "BULLISH", bullish_reasons
    elif total <= -settings.transition_entry_score and len(bearish_reasons) >= 2:
        direction, reasons = "BEARISH", bearish_reasons
    elif total >= settings.transition_entry_score and len(bullish_reasons) >= 2:
        direction, reasons = "BULLISH", bullish_reasons

    if direction is None:
        return {
            "active": False,
            "direction": None,
            "severity": "NONE",
            "warning": None,
            "action": "NO_RESTRICTION",
            "reasons": [],
        }
    severity = "HIGH" if len(reasons) >= 4 or abs(total) >= 5 else "MEDIUM"
    old_trend = "bullish" if direction == "BEARISH" else "bearish"
    return {
        "active": True,
        "direction": direction,
        "severity": severity,
        "warning": f"{old_trend.upper()}_STRUCTURE_UNDER_PRESSURE",
        "action": "DISABLE_NEW_BUYS" if direction == "BEARISH" else "DISABLE_NEW_SELLS",
        "reasons": reasons,
    }
