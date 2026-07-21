from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any


@dataclass(slots=True)
class SnapshotMeta:
    snapshot_id: str
    schema_version: str
    collector_version: str
    collected_at_utc: datetime
    symbol: str
    collected_at_server: datetime | None = None
    broker_utc_offset_minutes: int = 0
    terminal_name: str | None = None
    company: str | None = None
    server: str | None = None


@dataclass(slots=True)
class MarketSnapshot:
    meta: SnapshotMeta
    symbol_specification: dict[str, Any]
    current_tick: dict[str, Any]
    tick_summary: dict[str, Any]
    candles: dict[str, dict[str, Any]]
    account: dict[str, Any]
    positions: list[dict[str, Any]] = field(default_factory=list)
    pending_orders: list[dict[str, Any]] = field(default_factory=list)
    recent_deals: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
