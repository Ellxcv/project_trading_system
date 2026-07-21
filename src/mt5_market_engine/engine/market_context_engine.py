from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from ..config import Settings
from ..exceptions import MarketEngineError
from ..features import (
    analyze_structure,
    analyze_trend_health,
    build_market_identity,
    calculate_momentum,
    classify_volatility,
)
from ..features.common import closed_candles, parse_time
from .confirmation import detect_confirmation
from .directional_score import calculate_directional_score
from .hysteresis import apply_hysteresis
from .state_classifier import classify_candidate_state
from .warnings import detect_early_warning


def _current_leg(external: dict[str, Any], internal: dict[str, Any]) -> str:
    external_trend = external.get("trend")
    leg = internal.get("current_leg")
    if external_trend == "BULLISH" and leg == "BEARISH":
        return "BEARISH_PULLBACK"
    if external_trend == "BEARISH" and leg == "BULLISH":
        return "BULLISH_PULLBACK"
    return leg or "UNCERTAIN"


def _structure_summary(
    context: dict[str, Any],
    external: dict[str, Any],
    internal: dict[str, Any],
    short_term: dict[str, Any],
    micro: dict[str, Any],
) -> dict[str, Any]:
    context_trend = context.get("trend")
    external_trend = external.get("trend")
    alignment = "ALIGNED" if context_trend == external_trend else "MIXED"
    return {
        "higher_timeframe": context,
        "external": external,
        "internal": internal,
        "short_term": short_term,
        "micro": micro,
        "higher_external_alignment": alignment,
        "current_leg": _current_leg(external, internal),
    }


def _reasons(
    structure: dict[str, Any],
    momentum: dict[str, Any],
    trend_health: dict[str, Any],
    warning: dict[str, Any],
    score: dict[str, Any],
) -> list[str]:
    reasons: list[str] = []
    external = structure["external"]
    internal = structure["internal"]
    short_term = structure["short_term"]
    reasons.append(
        f"external structure {external.get('trend', 'UNCERTAIN').lower()} "
        f"({external.get('structure_phase', 'UNKNOWN').lower()})"
    )
    reasons.append(
        f"internal structure {internal.get('trend', 'UNCERTAIN').lower()} "
        f"({internal.get('structure_phase', 'UNKNOWN').lower()})"
    )
    reasons.append(
        f"short-term structure {short_term.get('trend', 'UNCERTAIN').lower()} "
        f"({short_term.get('structure_phase', 'UNKNOWN').lower()})"
    )
    reasons.append(
        f"actual momentum {momentum.get('direction', 'NEUTRAL').lower()} "
        f"{float(momentum.get('velocity_atr') or 0.0):.2f} ATR"
    )
    reasons.append(f"trend health {trend_health.get('status', 'UNCERTAIN').lower()}")
    if external.get("distance_to_protected_atr") is not None:
        reasons.append(
            f"protected swing {external.get('protected_status', 'UNKNOWN').lower()} at "
            f"{float(external['distance_to_protected_atr']):.2f} ATR"
        )
    reasons.extend(warning.get("reasons", []))
    reasons.append(f"directional score {float(score['total']):.2f}")
    return list(dict.fromkeys(reasons))


def _invalidations(
    warning: dict[str, Any], internal: dict[str, Any], settings: Settings
) -> list[str]:
    direction = warning.get("direction")
    if direction == "BEARISH":
        high = internal.get("last_swing_high")
        level = f" {float(high['price']):.5f}" if high else ""
        return [
            f"closed price reclaims internal swing high{level}",
            f"directional score rises above {-settings.engine.transition_exit_score:.2f}",
        ]
    if direction == "BULLISH":
        low = internal.get("last_swing_low")
        level = f" {float(low['price']):.5f}" if low else ""
        return [
            f"closed price loses internal swing low{level}",
            f"directional score falls below {settings.engine.transition_exit_score:.2f}",
        ]
    return []


def analyze_market_context(
    snapshot: dict[str, Any], settings: Settings, previous_state: dict[str, Any] | None = None
) -> tuple[dict[str, Any], dict[str, Any]]:
    required_timeframes = {
        settings.structure.context_timeframe,
        settings.structure.external_timeframe,
        settings.structure.internal_timeframe,
        settings.structure.momentum_timeframe,
        settings.structure.execution_timeframe,
        "D1",
    }
    missing = [
        timeframe for timeframe in required_timeframes if not closed_candles(snapshot, timeframe)
    ]
    if missing:
        raise MarketEngineError(
            f"Analysis requires closed candles for: {', '.join(sorted(missing))}"
        )

    context_candles = closed_candles(snapshot, settings.structure.context_timeframe)
    external_candles = closed_candles(snapshot, settings.structure.external_timeframe)
    internal_candles = closed_candles(snapshot, settings.structure.internal_timeframe)
    momentum_candles = closed_candles(snapshot, settings.structure.momentum_timeframe)
    execution_candles = closed_candles(snapshot, settings.structure.execution_timeframe)
    tick_size = float(snapshot.get("symbol_specification", {}).get("trade_tick_size") or 0.0)

    context_structure = analyze_structure(
        context_candles,
        settings.features,
        settings.structure,
        settings.structure.context_timeframe,
        tick_size,
    )
    external = analyze_structure(
        external_candles,
        settings.features,
        settings.structure,
        settings.structure.external_timeframe,
        tick_size,
    )
    internal = analyze_structure(
        internal_candles,
        settings.features,
        settings.structure,
        settings.structure.internal_timeframe,
        tick_size,
    )
    short_term = analyze_structure(
        momentum_candles,
        settings.features,
        settings.structure,
        settings.structure.momentum_timeframe,
        tick_size,
    )
    micro = analyze_structure(
        execution_candles,
        settings.features,
        settings.structure,
        settings.structure.execution_timeframe,
        tick_size,
    )
    structure = _structure_summary(context_structure, external, internal, short_term, micro)
    volatility = classify_volatility(internal_candles, settings.features)
    identity = build_market_identity(
        snapshot, volatility, settings.market.broker_utc_offset_minutes
    )
    momentum = calculate_momentum(
        momentum_candles, snapshot.get("tick_summary", {}), settings.features
    )
    trend_health = analyze_trend_health(external, internal, momentum)
    score = calculate_directional_score(
        context_structure, external, internal, momentum, trend_health, identity
    )
    warning = detect_early_warning(
        external, internal, short_term, momentum, trend_health, score, settings.engine
    )
    confirmation = detect_confirmation(
        warning, external, internal, momentum, score, settings.engine
    )
    candidate = classify_candidate_state(
        external,
        internal,
        momentum,
        trend_health,
        score,
        warning,
        confirmation,
        settings.engine,
    )
    last_bar_value = momentum_candles[-1]["timestamp_utc"]
    last_bar_time = (
        last_bar_value.isoformat()
        if isinstance(last_bar_value, datetime)
        else parse_time(last_bar_value).isoformat()
    )
    market_state, persisted_state = apply_hysteresis(
        candidate, float(score["total"]), last_bar_time, previous_state, settings.engine
    )
    market_state["raw_candidate"] = candidate

    output = {
        "analysis_meta": {
            "snapshot_id": snapshot["meta"].get("snapshot_id"),
            "schema_version": "1.2.0",
            "analyzed_at_utc": datetime.now(timezone.utc).isoformat(),
            "last_closed_momentum_bar": last_bar_time,
        },
        "market_identity": identity,
        "structure": structure,
        "volatility": volatility,
        "momentum": momentum,
        "trend_health": trend_health,
        "directional_score": score,
        "market_state": market_state,
        "warning": warning,
        "confirmation": confirmation,
        "execution": {
            "analysis_only": True,
            "action": confirmation["action"] if warning["active"] else "WAIT_FOR_CONTEXT",
            "orders_allowed": False,
        },
        "reasons": _reasons(structure, momentum, trend_health, warning, score),
        "invalidations": _invalidations(warning, internal, settings),
    }
    return output, persisted_state
