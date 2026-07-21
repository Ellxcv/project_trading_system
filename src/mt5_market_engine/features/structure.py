from __future__ import annotations

from copy import deepcopy
from typing import Any

from ..config import FeatureSettings, StructureSettings
from .swings import accept_pivot, classify_pivot, detect_raw_pivots
from .volatility import calculate_atr_series


def _buffer(atr: float, tick_size: float, settings: StructureSettings) -> float:
    return max(atr * settings.break_buffer_atr, tick_size * settings.break_buffer_ticks)


def _equality_tolerance(atr: float, tick_size: float, settings: StructureSettings) -> float:
    return max(
        atr * settings.equal_tolerance_atr,
        tick_size * settings.equal_tolerance_ticks,
    )


def _latest_by_direction(
    points: list[dict[str, Any]], direction: int, before_index: int | None = None
) -> dict[str, Any] | None:
    return next(
        (
            point
            for point in reversed(points)
            if int(point["direction"]) == direction
            and (before_index is None or int(point["index"]) < before_index)
        ),
        None,
    )


def _impulse_origin(
    points: list[dict[str, Any]],
    direction: int,
    start_index: int,
    break_index: int,
) -> dict[str, Any] | None:
    candidates = [
        point
        for point in points
        if int(point["direction"]) == direction and start_index < int(point["index"]) < break_index
    ]
    if not candidates:
        return _latest_by_direction(points, direction, break_index)
    if direction == -1:
        return min(candidates, key=lambda point: float(point["price"]))
    return max(candidates, key=lambda point: float(point["price"]))


def _update_retests(
    candles: list[dict[str, Any]],
    bar_index: int,
    break_events: list[dict[str, Any]],
    settings: StructureSettings,
) -> list[dict[str, Any]]:
    generated: list[dict[str, Any]] = []
    candle = candles[bar_index]
    high = float(candle["high"])
    low = float(candle["low"])
    close = float(candle["close"])
    for event in break_events:
        if bar_index <= int(event["bar_index"]):
            continue
        if event["retest_status"] not in {"WAITING_FOR_RETEST", "RETEST_TOUCHED"}:
            continue
        level = float(event["level"])
        buffer = float(event["buffer"])
        bars_since = bar_index - int(event["bar_index"])
        event["bars_since_break"] = bars_since
        previous_status = event["retest_status"]
        if event["direction"] == "BULLISH":
            if close < level - buffer:
                event["retest_status"] = "FAILED_BREAKOUT"
            elif low <= level + buffer:
                event["retest_touched_at"] = candle["timestamp_utc"]
                event["retest_status"] = "HELD" if close > level else "RETEST_TOUCHED"
        else:
            if close > level + buffer:
                event["retest_status"] = "FAILED_BREAKOUT"
            elif high >= level - buffer:
                event["retest_touched_at"] = candle["timestamp_utc"]
                event["retest_status"] = "HELD" if close < level else "RETEST_TOUCHED"
        if (
            event["retest_status"] in {"WAITING_FOR_RETEST", "RETEST_TOUCHED"}
            and bars_since > settings.retest_max_bars
        ):
            event["retest_status"] = "NO_RETEST_CONTINUATION"
        if event["retest_status"] != previous_status and event["retest_status"] in {
            "HELD",
            "FAILED_BREAKOUT",
            "NO_RETEST_CONTINUATION",
        }:
            event["retest_resolved_at"] = candle["timestamp_utc"]
            generated.append(
                {
                    "id": f"{event['id']}-{event['retest_status']}",
                    "type": event["retest_status"],
                    "direction": event["direction"],
                    "level": level,
                    "bar_index": bar_index,
                    "timestamp_utc": candle["timestamp_utc"],
                    "source_break_event_id": event["id"],
                }
            )
    return generated


def _protected_status(
    protected: dict[str, Any] | None,
    current_price: float,
    current_atr: float,
    buffer: float,
    warning_atr: float,
) -> tuple[str, float | None, bool]:
    if protected is None:
        return "NOT_APPLICABLE", None, False
    price = float(protected["price"])
    if protected["kind"] == "LOW":
        distance = (current_price - price) / current_atr
        broken = current_price < price - buffer
    else:
        distance = (price - current_price) / current_atr
        broken = current_price > price + buffer
    if broken or protected.get("status") == "BROKEN":
        return "BROKEN", distance, True
    if distance < 0.5:
        return "DEFENSIVE", distance, False
    if distance <= warning_atr:
        return "THREATENED", distance, False
    if distance <= 2.0:
        return "WATCH", distance, False
    return "SAFE", distance, False


def analyze_structure(
    candles: list[dict[str, Any]],
    feature_settings: FeatureSettings,
    structure_settings: StructureSettings,
    timeframe: str,
    tick_size: float = 0.0,
) -> dict[str, Any]:
    atr_series = calculate_atr_series(candles, feature_settings.atr_period)
    current_atr = next((value for value in reversed(atr_series) if value is not None), None)
    if not candles or current_atr is None:
        return {"trend": "UNCERTAIN", "swings": [], "last_event": None}

    pivot_settings = structure_settings.pivot_for(timeframe)
    raw_pivots = detect_raw_pivots(
        candles, atr_series, pivot_settings, structure_settings, timeframe
    )
    pivots_by_confirmation = {int(pivot["confirmed_at_index"]): pivot for pivot in raw_pivots}
    accepted: list[dict[str, Any]] = []
    events: list[dict[str, Any]] = []
    break_events: list[dict[str, Any]] = []
    protected_history: list[dict[str, Any]] = []
    protected: dict[str, Any] | None = None
    support: dict[str, Any] | None = None
    resistance: dict[str, Any] | None = None
    trend = "UNCERTAIN"
    pending_choch_direction: str | None = None
    broken_keys: set[tuple[str, str]] = set()

    for bar_index, candle in enumerate(candles):
        events.extend(_update_retests(candles, bar_index, break_events, structure_settings))
        atr = atr_series[bar_index]
        if atr is None or atr <= 0:
            continue
        price_buffer = _buffer(atr, tick_size, structure_settings)
        candidate = pivots_by_confirmation.get(bar_index)
        label: str | None = None
        accepted_pivot: dict[str, Any] | None = None
        if candidate is not None:
            is_accepted, rejection_reason = accept_pivot(candidate, accepted)
            candidate["accepted"] = is_accepted
            candidate["rejection_reason"] = rejection_reason
            if is_accepted:
                equality = _equality_tolerance(atr, tick_size, structure_settings)
                label, structure_code = classify_pivot(candidate, accepted, equality)
                previous_same = _latest_by_direction(accepted, int(candidate["direction"]))
                candidate["label"] = label or "UNCLASSIFIED"
                candidate["structure_code"] = structure_code
                candidate["timestamp_utc"] = candidate["pivot_time"]
                candidate["previous_same_kind_price"] = (
                    float(previous_same["price"]) if previous_same else None
                )
                candidate["difference_atr"] = (
                    (float(candidate["price"]) - float(previous_same["price"])) / atr
                    if previous_same
                    else None
                )
                accepted.append(candidate)
                accepted_pivot = candidate
                if label == "LH":
                    resistance = candidate
                elif label == "HL":
                    support = candidate

        close = float(candle["close"])
        previous_close = float(candles[bar_index - 1]["close"]) if bar_index else close
        high = float(candle["high"])
        low = float(candle["low"])
        trend_before = trend

        bullish_level = resistance
        bearish_level = support
        if trend == "BEARISH" and protected and protected["kind"] == "HIGH":
            bullish_level = protected
        elif trend == "BULLISH" and protected and protected["kind"] == "LOW":
            bearish_level = protected

        break_direction: str | None = None
        broken_level: dict[str, Any] | None = None
        if bullish_level is not None:
            level = float(bullish_level["price"])
            if (
                previous_close <= level + price_buffer
                and close > level + price_buffer
                and ("BULLISH", str(bullish_level["id"])) not in broken_keys
            ):
                break_direction = "BULLISH"
                broken_level = bullish_level
            elif high > level + price_buffer and close <= level + price_buffer:
                events.append(
                    {
                        "id": f"{timeframe}-BULLISH-SWEEP-{candle['timestamp_utc']}",
                        "type": "SWEEP",
                        "direction": "BULLISH",
                        "level": level,
                        "bar_index": bar_index,
                        "timestamp_utc": candle["timestamp_utc"],
                        "level_pivot_id": bullish_level["id"],
                    }
                )
        if break_direction is None and bearish_level is not None:
            level = float(bearish_level["price"])
            if (
                previous_close >= level - price_buffer
                and close < level - price_buffer
                and ("BEARISH", str(bearish_level["id"])) not in broken_keys
            ):
                break_direction = "BEARISH"
                broken_level = bearish_level
            elif low < level - price_buffer and close >= level - price_buffer:
                events.append(
                    {
                        "id": f"{timeframe}-BEARISH-SWEEP-{candle['timestamp_utc']}",
                        "type": "SWEEP",
                        "direction": "BEARISH",
                        "level": level,
                        "bar_index": bar_index,
                        "timestamp_utc": candle["timestamp_utc"],
                        "level_pivot_id": bearish_level["id"],
                    }
                )

        if break_direction and broken_level:
            event_type = (
                "CHOCH"
                if (trend_before == "BULLISH" and break_direction == "BEARISH")
                or (trend_before == "BEARISH" and break_direction == "BULLISH")
                else "BOS"
            )
            trend = break_direction
            event_id = f"{timeframe}-{event_type}-{candle['timestamp_utc']}"
            event = {
                "id": event_id,
                "type": event_type,
                "direction": break_direction,
                "level": float(broken_level["price"]),
                "level_pivot_id": broken_level["id"],
                "broken_swing_label": broken_level.get("label"),
                "bar_index": bar_index,
                "timestamp_utc": candle["timestamp_utc"],
                "break_close": close,
                "buffer": price_buffer,
                "trend_before": trend_before,
                "trend_after": trend,
                "retest_status": "WAITING_FOR_RETEST",
                "bars_since_break": 0,
                "reversal_confirmation": (
                    event_type == "BOS" and pending_choch_direction == break_direction
                ),
            }
            events.append(event)
            break_events.append(event)
            broken_keys.add((break_direction, str(broken_level["id"])))
            if event_type == "CHOCH":
                pending_choch_direction = break_direction
                if protected is not None:
                    protected["status"] = "BROKEN"
                    protected["broken_at"] = candle["timestamp_utc"]
                    protected["broken_by_event_id"] = event_id
                    protected_history.append(deepcopy(protected))
                    protected = None
            else:
                origin_direction = -1 if break_direction == "BULLISH" else 1
                previous_directional_break = next(
                    (
                        prior
                        for prior in reversed(break_events[:-1])
                        if prior["direction"] == break_direction
                    ),
                    None,
                )
                origin_start = (
                    int(previous_directional_break["bar_index"])
                    if previous_directional_break
                    else -1
                )
                origin = _impulse_origin(accepted, origin_direction, origin_start, bar_index)
                if origin is not None:
                    if protected is not None and protected.get("status") == "ACTIVE":
                        protected["status"] = "REPLACED"
                        protected["replaced_at"] = candle["timestamp_utc"]
                        protected_history.append(deepcopy(protected))
                    protected = {
                        "id": f"{event_id}-PROTECTED-{origin['kind']}",
                        "kind": origin["kind"],
                        "price": float(origin["price"]),
                        "source_pivot_id": origin["id"],
                        "source_pivot_label": origin.get("label"),
                        "created_by_event_id": event_id,
                        "created_at": candle["timestamp_utc"],
                        "status": "ACTIVE",
                    }
                if pending_choch_direction == break_direction:
                    pending_choch_direction = None

        if accepted_pivot is not None:
            if (trend == "BULLISH" and label == "HH") or (trend == "BEARISH" and label == "LH"):
                resistance = accepted_pivot
            if (trend == "BULLISH" and label == "HL") or (trend == "BEARISH" and label == "LL"):
                support = accepted_pivot

    highs = [point for point in accepted if point["kind"] == "HIGH"]
    lows = [point for point in accepted if point["kind"] == "LOW"]
    current_price = float(candles[-1]["close"])
    current_buffer = _buffer(current_atr, tick_size, structure_settings)
    status, distance_atr, protected_broken = _protected_status(
        protected,
        current_price,
        current_atr,
        current_buffer,
        structure_settings.protected_warning_atr,
    )
    if protected is not None:
        protected["proximity_status"] = status
        protected["distance_atr"] = distance_atr

    last_pivot = accepted[-1] if accepted else None
    current_leg = "UNCERTAIN"
    if last_pivot is not None:
        if last_pivot["kind"] == "LOW" and current_price >= float(last_pivot["price"]):
            current_leg = "BULLISH"
        elif last_pivot["kind"] == "HIGH" and current_price <= float(last_pivot["price"]):
            current_leg = "BEARISH"

    last_break = break_events[-1] if break_events else None
    latest_event = events[-1] if events else None
    output_trend = trend
    if trend == "UNCERTAIN" and support is not None and resistance is not None:
        output_trend = "RANGE"
    protected_low = float(protected["price"]) if protected and protected["kind"] == "LOW" else None
    protected_high = (
        float(protected["price"]) if protected and protected["kind"] == "HIGH" else None
    )
    return {
        "timeframe": timeframe,
        "trend": output_trend,
        "transition_pending": pending_choch_direction,
        "structure_phase": (
            "TRANSITION"
            if pending_choch_direction is not None
            else "CONFIRMED"
            if output_trend in {"BULLISH", "BEARISH"}
            else output_trend
        ),
        "current_leg": current_leg,
        "atr": current_atr,
        "pivot_settings": {
            "left_bars": pivot_settings.left_bars,
            "right_bars": pivot_settings.right_bars,
        },
        "last_swing_high": highs[-1] if highs else None,
        "previous_swing_high": highs[-2] if len(highs) >= 2 else None,
        "last_swing_low": lows[-1] if lows else None,
        "previous_swing_low": lows[-2] if len(lows) >= 2 else None,
        "active_support": support,
        "active_resistance": resistance,
        "protected_swing": protected,
        "protected_history": protected_history[-10:],
        "protected_low": protected_low,
        "protected_high": protected_high,
        "distance_to_protected_atr": distance_atr,
        "protected_status": status,
        "protected_broken": protected_broken,
        "last_event": last_break,
        "latest_event": latest_event,
        "retest_status": last_break["retest_status"] if last_break else "NONE",
        "failed_breakout": any(event["type"] == "FAILED_BREAKOUT" for event in events[-20:]),
        "swing_count": len(accepted),
        "raw_pivot_count": len(raw_pivots),
        "recent_raw_pivots": raw_pivots[-20:],
        "recent_swings": accepted[-20:],
        "recent_events": events[-30:],
    }
