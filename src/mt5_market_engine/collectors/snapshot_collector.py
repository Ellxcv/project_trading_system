from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from .. import __version__
from ..config import Settings
from ..exceptions import CollectionError
from ..models import MarketSnapshot, SnapshotMeta
from ..mt5.account_data import collect_account
from ..mt5.market_data import (
    broker_timezone,
    collect_candles,
    collect_current_tick,
    collect_symbol_specification,
    collect_tick_summary,
)
from ..mt5.trading_data import collect_orders, collect_positions, collect_recent_deals


def collect_snapshot(mt5: Any, settings: Settings, now: datetime | None = None) -> MarketSnapshot:
    collected_at = now or datetime.now(timezone.utc)
    if collected_at.tzinfo is None:
        raise CollectionError("Collection time must be timezone-aware")
    collected_at = collected_at.astimezone(timezone.utc)
    symbol = settings.market.symbol
    broker_offset = settings.market.broker_utc_offset_minutes

    terminal = mt5.terminal_info()
    if terminal is None:
        raise CollectionError(f"No terminal information: {mt5.last_error()}")
    terminal_raw = terminal._asdict()
    account = collect_account(mt5)
    specification = collect_symbol_specification(mt5, symbol)
    point = float(specification.get("point") or 0.0)
    candles = {
        timeframe: collect_candles(
            mt5,
            symbol,
            timeframe,
            settings.market.candle_counts[timeframe],
            collected_at,
            broker_offset,
        )
        for timeframe in settings.market.timeframes
    }
    stamp = collected_at.strftime("%Y%m%dT%H%M%S%fZ")
    return MarketSnapshot(
        meta=SnapshotMeta(
            snapshot_id=f"{symbol}_{stamp}_{uuid4().hex[:8]}",
            schema_version="1.1.0",
            collector_version=__version__,
            collected_at_utc=collected_at,
            symbol=symbol,
            collected_at_server=collected_at.astimezone(broker_timezone(broker_offset)),
            broker_utc_offset_minutes=broker_offset,
            terminal_name=terminal_raw.get("name"),
            company=terminal_raw.get("company") or account.get("company"),
            server=account.get("server"),
        ),
        symbol_specification=specification,
        current_tick=collect_current_tick(mt5, symbol, point, broker_offset),
        tick_summary=collect_tick_summary(
            mt5, symbol, collected_at, settings.market.tick_window_seconds
        ),
        candles=candles,
        account=account,
        positions=collect_positions(mt5, symbol, broker_offset),
        pending_orders=collect_orders(mt5, symbol, broker_offset),
        recent_deals=collect_recent_deals(
            mt5,
            symbol,
            collected_at,
            settings.market.history_days,
            settings.market.history_limit,
            broker_offset,
        ),
    )
