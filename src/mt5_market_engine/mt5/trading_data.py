from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from ..exceptions import CollectionError
from .market_data import namedtuple_dict, utc_from_timestamp


def _records(values: Any, time_fields: tuple[str, ...]) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for value in values or ():
        item = namedtuple_dict(value)
        for field in time_fields:
            if item.get(field):
                item[f"{field}_utc"] = utc_from_timestamp(item[field])
        result.append(item)
    return result


def collect_positions(mt5: Any, symbol: str) -> list[dict[str, Any]]:
    values = mt5.positions_get(symbol=symbol)
    if values is None:
        raise CollectionError(f"Unable to collect positions: {mt5.last_error()}")
    return _records(values, ("time", "time_update"))


def collect_orders(mt5: Any, symbol: str) -> list[dict[str, Any]]:
    values = mt5.orders_get(symbol=symbol)
    if values is None:
        raise CollectionError(f"Unable to collect orders: {mt5.last_error()}")
    return _records(values, ("time_setup", "time_expiration", "time_done"))


def collect_recent_deals(mt5: Any, symbol: str, now: datetime, days: int, limit: int) -> list[dict[str, Any]]:
    values = mt5.history_deals_get(now - timedelta(days=days), now, group=f"*{symbol}*")
    if values is None:
        raise CollectionError(f"Unable to collect deal history: {mt5.last_error()}")
    records = _records(values, ("time",))
    records.sort(key=lambda item: item.get("time", 0))
    return records[-limit:]

