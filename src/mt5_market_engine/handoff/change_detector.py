from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import json
from typing import Any


STRUCTURE_LAYERS = (
    "higher_timeframe",
    "external",
    "internal",
    "short_term",
    "micro",
)


@dataclass(frozen=True, slots=True)
class DispatchDecision:
    dispatch_type: str | None
    triggers: list[str]
    changes: list[dict[str, Any]]
    projection: dict[str, Any]
    fingerprint: str


def _event_identity(event: Any) -> dict[str, Any] | None:
    if not isinstance(event, dict) or not event:
        return None
    return {
        key: event.get(key)
        for key in ("id", "type", "direction", "timestamp_utc", "reversal_confirmation")
        if key in event
    }


def material_projection(analysis: dict[str, Any]) -> dict[str, Any]:
    structure = analysis.get("structure", {})
    layers: dict[str, Any] = {}
    for name in STRUCTURE_LAYERS:
        layer = structure.get(name, {})
        layers[name] = {
            "trend": layer.get("trend"),
            "structure_phase": layer.get("structure_phase"),
            "current_leg": layer.get("current_leg"),
            "transition_pending": layer.get("transition_pending"),
            "protected_status": layer.get("protected_status"),
            "protected_broken": layer.get("protected_broken"),
            "retest_status": layer.get("retest_status"),
            "failed_breakout": bool(layer.get("failed_breakout")),
            "last_event": _event_identity(layer.get("last_event")),
            "latest_event": _event_identity(layer.get("latest_event")),
        }
    momentum = analysis.get("momentum", {})
    warning = analysis.get("warning", {})
    confirmation = analysis.get("confirmation", {})
    state = analysis.get("market_state", {})
    return {
        "volatility_regime": analysis.get("volatility", {}).get("regime"),
        "structure": layers,
        "higher_external_alignment": structure.get("higher_external_alignment"),
        "current_leg": structure.get("current_leg"),
        "momentum": {
            "direction": momentum.get("direction"),
            "closed_candle_direction": momentum.get("closed_candle_direction"),
            "strength": momentum.get("strength"),
        },
        "trend_health": analysis.get("trend_health", {}).get("status"),
        "score_classification": analysis.get("directional_score", {}).get("classification"),
        "market_state": {
            "current": state.get("current"),
            "raw_candidate": state.get("raw_candidate"),
        },
        "warning": {
            "active": warning.get("active"),
            "direction": warning.get("direction"),
            "severity": warning.get("severity"),
            "action": warning.get("action"),
        },
        "confirmation": {
            "transition_confirmed": confirmation.get("transition_confirmed"),
            "direction": confirmation.get("direction"),
            "action": confirmation.get("action"),
        },
    }


def projection_fingerprint(projection: dict[str, Any]) -> str:
    canonical = json.dumps(projection, default=str, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _flatten(value: Any, prefix: str = "") -> dict[str, Any]:
    if not isinstance(value, dict):
        return {prefix: value}
    result: dict[str, Any] = {}
    for key, child in value.items():
        path = f"{prefix}.{key}" if prefix else key
        if isinstance(child, dict):
            result.update(_flatten(child, path))
        else:
            result[path] = child
    return result


def projection_changes(
    previous: dict[str, Any] | None, current: dict[str, Any]
) -> list[dict[str, Any]]:
    if previous is None:
        return []
    before = _flatten(previous)
    after = _flatten(current)
    changes: list[dict[str, Any]] = []
    for field in sorted(set(before) | set(after)):
        if before.get(field) != after.get(field):
            changes.append(
                {"field": field, "previous": before.get(field), "current": after.get(field)}
            )
    return changes


def _parse_time(value: Any) -> datetime | None:
    if not value:
        return None
    parsed = datetime.fromisoformat(str(value))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def decide_dispatch(
    analysis: dict[str, Any],
    state: dict[str, Any],
    now: datetime,
    heartbeat_minutes: int,
    has_pending: bool = False,
) -> DispatchDecision:
    projection = material_projection(analysis)
    fingerprint = projection_fingerprint(projection)
    previous = state.get("last_material_projection")
    previous_fingerprint = state.get("last_material_fingerprint")
    changes = projection_changes(previous, projection)
    if previous is None:
        return DispatchDecision("EVENT", ["INITIAL_CONTEXT"], [], projection, fingerprint)
    if previous_fingerprint != fingerprint:
        triggers = [change["field"] for change in changes]
        return DispatchDecision("EVENT", triggers, changes, projection, fingerprint)

    last_sent = _parse_time(state.get("last_successful_dispatch_at_utc"))
    heartbeat_due = last_sent is None or now.astimezone(timezone.utc) - last_sent >= timedelta(
        minutes=heartbeat_minutes
    )
    if heartbeat_due and not has_pending:
        return DispatchDecision(
            "HEARTBEAT", ["HEARTBEAT_INTERVAL_ELAPSED"], [], projection, fingerprint
        )
    return DispatchDecision(None, [], [], projection, fingerprint)
