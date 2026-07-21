from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from ..exceptions import CollectionError
from .timeframes import TIMEFRAME_SECONDS, resolve_timeframe


def broker_timezone(offset_minutes: int) -> timezone:
    return timezone(timedelta(minutes=offset_minutes))


def server_from_timestamp(value: int | float, offset_minutes: int) -> datetime:
    wall_clock = datetime.fromtimestamp(float(value), tz=timezone.utc)
    return wall_clock.replace(tzinfo=broker_timezone(offset_minutes))


def utc_from_timestamp(value: int | float, offset_minutes: int = 0) -> datetime:
    return server_from_timestamp(value, offset_minutes).astimezone(timezone.utc)


def namedtuple_dict(value: Any) -> dict[str, Any]:
    if value is None:
        return {}
    if hasattr(value, "_asdict"):
        return dict(value._asdict())
    raise CollectionError(f"Unexpected MT5 response type: {type(value).__name__}")


def collect_symbol_specification(mt5: Any, symbol: str) -> dict[str, Any]:
    if not mt5.symbol_select(symbol, True):
        raise CollectionError(f"Unable to select symbol {symbol}: {mt5.last_error()}")
    info = mt5.symbol_info(symbol)
    if info is None:
        raise CollectionError(f"No symbol information for {symbol}: {mt5.last_error()}")
    raw = namedtuple_dict(info)
    keys = (
        "name",
        "description",
        "currency_base",
        "currency_profit",
        "digits",
        "point",
        "trade_tick_size",
        "trade_tick_value",
        "trade_contract_size",
        "volume_min",
        "volume_max",
        "volume_step",
        "trade_stops_level",
        "trade_freeze_level",
        "swap_long",
        "swap_short",
        "margin_initial",
        "trade_mode",
    )
    return {key: raw.get(key) for key in keys}


def collect_current_tick(
    mt5: Any, symbol: str, point: float, broker_offset_minutes: int
) -> dict[str, Any]:
    tick = mt5.symbol_info_tick(symbol)
    if tick is None:
        raise CollectionError(f"No current tick for {symbol}: {mt5.last_error()}")
    raw = namedtuple_dict(tick)
    bid = float(raw.get("bid", 0.0))
    ask = float(raw.get("ask", 0.0))
    spread_price = ask - bid
    return {
        "time_server": server_from_timestamp(raw["time"], broker_offset_minutes),
        "time_utc": utc_from_timestamp(raw["time"], broker_offset_minutes),
        "time_msc": raw.get("time_msc"),
        "bid": bid,
        "ask": ask,
        "last": float(raw.get("last", 0.0)),
        "mid_price": (bid + ask) / 2,
        "spread_price": spread_price,
        "spread_points": round(spread_price / point) if point else None,
        "volume": raw.get("volume"),
        "volume_real": raw.get("volume_real"),
        "flags": raw.get("flags"),
    }


def collect_candles(
    mt5: Any,
    symbol: str,
    timeframe: str,
    closed_count: int,
    now: datetime,
    broker_offset_minutes: int,
) -> dict[str, Any]:
    seconds = TIMEFRAME_SECONDS[timeframe]
    rates = mt5.copy_rates_from_pos(symbol, resolve_timeframe(mt5, timeframe), 0, closed_count + 1)
    if rates is None or len(rates) == 0:
        raise CollectionError(f"No {timeframe} rates for {symbol}: {mt5.last_error()}")

    candles: list[dict[str, Any]] = []
    for rate in rates:
        item = {
            name: rate[name].item() if hasattr(rate[name], "item") else rate[name]
            for name in rate.dtype.names
        }
        raw_time = item.pop("time")
        item["timestamp_server"] = server_from_timestamp(raw_time, broker_offset_minutes)
        item["timestamp_utc"] = utc_from_timestamp(raw_time, broker_offset_minutes)
        candles.append(item)
    candles.sort(key=lambda item: item["timestamp_utc"])

    forming = None
    if candles and candles[-1]["timestamp_utc"] + timedelta(seconds=seconds) > now:
        forming = candles.pop()
        forming["seconds_remaining"] = max(
            0, int((forming["timestamp_utc"] + timedelta(seconds=seconds) - now).total_seconds())
        )
    return {"closed_candles": candles[-closed_count:], "forming_candle": forming}


def collect_tick_summary(
    mt5: Any, symbol: str, now: datetime, window_seconds: int
) -> dict[str, Any]:
    start = now - timedelta(seconds=window_seconds)
    ticks = mt5.copy_ticks_range(symbol, start, now, mt5.COPY_TICKS_ALL)
    if ticks is None:
        raise CollectionError(f"Unable to collect ticks for {symbol}: {mt5.last_error()}")
    rows = list(ticks)
    if not rows:
        return {"window_seconds": window_seconds, "tick_count": 0, "status": "no_ticks"}

    bids = [float(row["bid"]) for row in rows]
    asks = [float(row["ask"]) for row in rows]
    spreads = [ask - bid for bid, ask in zip(bids, asks)]
    mids = [(bid + ask) / 2 for bid, ask in zip(bids, asks)]
    changes = [current - previous for previous, current in zip(mids, mids[1:])]
    up_ticks = sum(change > 0 for change in changes)
    down_ticks = sum(change < 0 for change in changes)
    directional = up_ticks + down_ticks
    return {
        "window_seconds": window_seconds,
        "tick_count": len(rows),
        "average_spread_price": sum(spreads) / len(spreads),
        "maximum_spread_price": max(spreads),
        "up_ticks": up_ticks,
        "down_ticks": down_ticks,
        "tick_imbalance": (up_ticks - down_ticks) / directional if directional else 0.0,
        "price_change": mids[-1] - mids[0],
        "price_velocity_per_second": (mids[-1] - mids[0]) / window_seconds,
        "status": "ok",
    }
