from __future__ import annotations

from copy import deepcopy
import json
from typing import Any

from ..config import ChatGPTHandoffSettings


STRUCTURE_SCALARS = (
    "timeframe",
    "trend",
    "transition_pending",
    "structure_phase",
    "current_leg",
    "atr",
    "pivot_settings",
    "distance_to_protected_atr",
    "protected_status",
    "protected_broken",
    "retest_status",
    "swing_count",
    "raw_pivot_count",
)

SWING_FIELDS = (
    "id",
    "kind",
    "label",
    "pivot_time",
    "confirmed_at",
    "price",
    "prominence_atr",
    "accepted",
    "previous_same_kind_price",
    "difference_atr",
)

EVENT_FIELDS = (
    "id",
    "type",
    "direction",
    "level",
    "timestamp_utc",
    "level_pivot_id",
    "source_break_event_id",
    "broken_swing_label",
    "break_close",
    "buffer",
    "trend_before",
    "trend_after",
    "retest_status",
    "bars_since_break",
    "reversal_confirmation",
    "retest_touched_at",
    "retest_resolved_at",
)

PROTECTED_FIELDS = (
    "id",
    "kind",
    "price",
    "source_pivot_id",
    "source_pivot_label",
    "created_by_event_id",
    "created_at",
    "status",
    "proximity_status",
    "distance_atr",
    "broken_by_event_id",
    "broken_at",
    "replaced_by_event_id",
    "replaced_at",
)

LEVEL_FIELDS = (
    "id",
    "kind",
    "label",
    "price",
    "pivot_time",
    "confirmed_at",
)


def _selected(source: dict[str, Any], keys: tuple[str, ...]) -> dict[str, Any]:
    return {key: deepcopy(source.get(key)) for key in keys if key in source}


def _focused_structure(
    layer: dict[str, Any], recent_pivots: int, recent_events: int
) -> dict[str, Any]:
    selected = _selected(layer, STRUCTURE_SCALARS)
    for name in (
        "last_swing_high",
        "last_swing_low",
    ):
        value = layer.get(name)
        selected[name] = _selected(value, SWING_FIELDS) if isinstance(value, dict) else None
    for name in ("active_support", "active_resistance"):
        value = layer.get(name)
        selected[name] = _selected(value, LEVEL_FIELDS) if isinstance(value, dict) else None
    for name in ("protected_swing",):
        value = layer.get(name)
        selected[name] = _selected(value, PROTECTED_FIELDS) if isinstance(value, dict) else None
    for name in ("last_event", "latest_event"):
        value = layer.get(name)
        selected[name] = _selected(value, EVENT_FIELDS) if isinstance(value, dict) else None
    failed_breakout = layer.get("failed_breakout")
    selected["failed_breakout"] = (
        _selected(failed_breakout, EVENT_FIELDS)
        if isinstance(failed_breakout, dict)
        else bool(failed_breakout)
    )
    selected["recent_swings"] = [
        _selected(value, SWING_FIELDS)
        for value in layer.get("recent_swings", [])[-recent_pivots:]
        if isinstance(value, dict)
    ]
    selected["recent_events"] = [
        _selected(value, EVENT_FIELDS)
        for value in layer.get("recent_events", [])[-recent_events:]
        if isinstance(value, dict)
    ]
    return selected


def build_handoff_payload(
    analysis: dict[str, Any],
    settings: ChatGPTHandoffSettings,
    snapshot: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if settings.payload_mode == "full_analysis":
        context: dict[str, Any] = {"analysis": deepcopy(analysis)}
    else:
        structure = analysis.get("structure", {})
        context = {
            "analysis_meta": deepcopy(analysis.get("analysis_meta", {})),
            "market_identity": deepcopy(analysis.get("market_identity", {})),
            "volatility": deepcopy(analysis.get("volatility", {})),
            "structure": {
                name: _focused_structure(
                    structure.get(name, {}),
                    settings.include_recent_pivots,
                    settings.include_recent_events,
                )
                for name in (
                    "higher_timeframe",
                    "external",
                    "internal",
                    "short_term",
                    "micro",
                )
            },
            "structure_summary": {
                "higher_external_alignment": structure.get("higher_external_alignment"),
                "current_leg": structure.get("current_leg"),
            },
            "momentum": deepcopy(analysis.get("momentum", {})),
            "trend_health": deepcopy(analysis.get("trend_health", {})),
            "directional_score": deepcopy(analysis.get("directional_score", {})),
            "market_state": deepcopy(analysis.get("market_state", {})),
            "warning": deepcopy(analysis.get("warning", {})),
            "confirmation": deepcopy(analysis.get("confirmation", {})),
            "engine_reasons": deepcopy(analysis.get("reasons", [])),
            "invalidations": deepcopy(analysis.get("invalidations", [])),
        }
        displacement_events = context["momentum"].get("displacement_events")
        if isinstance(displacement_events, list):
            context["momentum"]["displacement_events"] = displacement_events[
                -settings.include_recent_events :
            ]

    if settings.include_raw_candles and snapshot is not None:
        context["raw_candles"] = deepcopy(snapshot.get("candles", {}))
    return context


def build_prompt(
    dispatch_id: str,
    dispatch_type: str,
    created_at_utc: str,
    triggers: list[str],
    changes: list[dict[str, Any]],
    context: dict[str, Any],
) -> str:
    event_label = "MARKET CONTEXT EVENT" if dispatch_type == "EVENT" else "15-MINUTE HEARTBEAT"
    envelope = {
        "dispatch": {
            "id": dispatch_id,
            "type": dispatch_type,
            "created_at_utc": created_at_utc,
            "triggers": triggers,
        },
        "material_changes": changes,
        "current_context": context,
    }
    payload = json.dumps(
        envelope,
        default=str,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return f"""[{event_label}]

You are interpreting deterministic market-context data produced by an analysis-only MT5 engine.

Rules:
- Use only the supplied data; never invent prices, events, timestamps, or missing evidence.
- Separate facts from interpretation.
- Explain conflicts between timeframes and distinguish early warning from confirmation.
- Treat market state as current context, not a prediction or an entry signal.
- Do not recommend an immediate order, position size, stop loss, or take profit.
- If data is insufficient or contradictory, say so explicitly.
- Respond in Indonesian.

Required output:
1. MARKET CONCLUSION: one concise paragraph.
2. CURRENT CONDITION: state, volatility, alignment, momentum, and trend health.
3. MATERIAL CHANGES: what changed and why it matters; say none for heartbeat.
4. SUPPORTING EVIDENCE: strongest evidence from the supplied data.
5. CONFLICTS AND RISKS: opposing evidence and unresolved lifecycle states.
6. SCENARIOS: bullish and bearish conditions, expressed conditionally, not as predictions.
7. MONITOR NEXT: exact structure, momentum, warning, or confirmation fields to watch.
8. ACTION: always ANALYSIS_ONLY.

DATA:
```json
{payload}
```
"""
