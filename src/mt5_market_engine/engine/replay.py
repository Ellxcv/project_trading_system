from __future__ import annotations

from datetime import timedelta, timezone
from typing import Any

from ..config import Settings
from ..exceptions import MarketEngineError
from ..features.common import parse_time
from ..mt5.timeframes import TIMEFRAME_SECONDS
from .market_context_engine import analyze_market_context


def _snapshot_at(
    snapshot: dict[str, Any], settings: Settings, evaluation_time: Any, reference_close: float
) -> dict[str, Any]:
    offset_zone = timezone(timedelta(minutes=settings.market.broker_utc_offset_minutes))
    candles: dict[str, dict[str, Any]] = {}
    for timeframe, candle_set in snapshot["candles"].items():
        seconds = TIMEFRAME_SECONDS.get(timeframe)
        if seconds is None:
            continue
        closed = [
            candle
            for candle in candle_set.get("closed_candles", [])
            if parse_time(candle["timestamp_utc"]) + timedelta(seconds=seconds) <= evaluation_time
        ]
        candles[timeframe] = {"closed_candles": closed, "forming_candle": None}

    point = float(snapshot.get("symbol_specification", {}).get("point") or 0.0)
    return {
        "meta": {
            **snapshot["meta"],
            "snapshot_id": f"replay_{evaluation_time.isoformat()}",
            "collected_at_utc": evaluation_time,
            "collected_at_server": evaluation_time.astimezone(offset_zone),
        },
        "symbol_specification": snapshot.get("symbol_specification", {}),
        "current_tick": {
            "time_utc": evaluation_time,
            "bid": reference_close,
            "ask": reference_close + point,
            "spread_price": point,
        },
        "tick_summary": {
            "status": "REPLAY_NO_TICK_DATA",
            "tick_count": 0,
            "tick_imbalance": 0.0,
            "average_spread_price": point,
        },
        "candles": candles,
        "account": {},
        "positions": [],
        "pending_orders": [],
        "recent_deals": [],
    }


def replay_market_context(
    snapshot: dict[str, Any], settings: Settings, bars: int = 50
) -> dict[str, Any]:
    timeframe = settings.structure.momentum_timeframe
    reference = snapshot["candles"][timeframe]["closed_candles"]
    selected = reference[-bars:]
    previous_state: dict[str, Any] | None = None
    results: list[dict[str, Any]] = []
    skipped: list[dict[str, str]] = []
    duration = timedelta(seconds=TIMEFRAME_SECONDS[timeframe])

    for candle in selected:
        evaluation_time = parse_time(candle["timestamp_utc"]) + duration
        replay_snapshot = _snapshot_at(snapshot, settings, evaluation_time, float(candle["close"]))
        try:
            analysis, previous_state = analyze_market_context(
                replay_snapshot, settings, previous_state
            )
        except MarketEngineError as exc:
            skipped.append({"evaluation_time_utc": evaluation_time.isoformat(), "reason": str(exc)})
            continue
        results.append(
            {
                "evaluation_time_utc": evaluation_time.isoformat(),
                "state": analysis["market_state"]["current"],
                "raw_candidate": analysis["market_state"]["raw_candidate"],
                "directional_score": analysis["directional_score"]["total"],
                "warning": analysis["warning"]["action"],
                "confirmation": analysis["confirmation"]["action"],
                "external_structure": analysis["structure"]["external"]["trend"],
                "internal_structure": analysis["structure"]["internal"]["trend"],
                "momentum": analysis["momentum"]["direction"],
            }
        )
    return {
        "source_snapshot_id": snapshot["meta"].get("snapshot_id"),
        "timeframe": timeframe,
        "requested_bars": bars,
        "processed_bars": len(results),
        "skipped_bars": skipped,
        "results": results,
    }
