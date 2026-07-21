from __future__ import annotations

from typing import Any

from ..config import EngineSettings


def detect_early_warning(
    external: dict[str, Any],
    internal: dict[str, Any],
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
