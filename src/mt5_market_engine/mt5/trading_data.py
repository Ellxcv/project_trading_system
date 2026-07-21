from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from ..exceptions import CollectionError
from .market_data import namedtuple_dict, server_from_timestamp, utc_from_timestamp


def _records(
    values: Any, time_fields: tuple[str, ...], broker_offset_minutes: int
) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for value in values or ():
        item = namedtuple_dict(value)
        for field in time_fields:
            if item.get(field):
                item[f"{field}_server"] = server_from_timestamp(item[field], broker_offset_minutes)
                item[f"{field}_utc"] = utc_from_timestamp(item[field], broker_offset_minutes)
        result.append(item)
    return result


def collect_positions(mt5: Any, symbol: str, broker_offset_minutes: int) -> list[dict[str, Any]]:
    values = mt5.positions_get(symbol=symbol)
    if values is None:
        raise CollectionError(f"Unable to collect positions: {mt5.last_error()}")
    return _records(values, ("time", "time_update"), broker_offset_minutes)


def collect_orders(mt5: Any, symbol: str, broker_offset_minutes: int) -> list[dict[str, Any]]:
    values = mt5.orders_get(symbol=symbol)
    if values is None:
        raise CollectionError(f"Unable to collect orders: {mt5.last_error()}")
    return _records(values, ("time_setup", "time_expiration", "time_done"), broker_offset_minutes)


def collect_recent_deals(
    mt5: Any,
    symbol: str,
    now: datetime,
    days: int,
    limit: int,
    broker_offset_minutes: int,
) -> list[dict[str, Any]]:
    values = mt5.history_deals_get(now - timedelta(days=days), now, group=f"*{symbol}*")
    if values is None:
        raise CollectionError(f"Unable to collect deal history: {mt5.last_error()}")
    records = _records(values, ("time",), broker_offset_minutes)
    records.sort(key=lambda item: item.get("time", 0))
    return records[-limit:]
