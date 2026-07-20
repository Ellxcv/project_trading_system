from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import os
import tomllib

from .exceptions import ConfigurationError


DEFAULT_COUNTS = {"D1": 200, "H4": 400, "H1": 750, "M15": 1000, "M5": 1500, "M1": 2000}


@dataclass(frozen=True, slots=True)
class MarketSettings:
    symbol: str = "XAUUSD"
    timeframes: tuple[str, ...] = ("D1", "H4", "H1", "M15", "M5", "M1")
    candle_counts: dict[str, int] = field(default_factory=lambda: DEFAULT_COUNTS.copy())
    tick_window_seconds: int = 60
    history_days: int = 90
    history_limit: int = 200


@dataclass(frozen=True, slots=True)
class StorageSettings:
    root: Path = Path("data")
    archive_snapshots: bool = True
    append_history: bool = True


@dataclass(frozen=True, slots=True)
class Credentials:
    login: int | None = None
    password: str | None = None
    server: str | None = None
    terminal_path: str | None = None


@dataclass(frozen=True, slots=True)
class Settings:
    market: MarketSettings
    storage: StorageSettings
    credentials: Credentials


def _positive_int(value: object, name: str) -> int:
    try:
        result = int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError) as exc:
        raise ConfigurationError(f"{name} must be an integer") from exc
    if result <= 0:
        raise ConfigurationError(f"{name} must be positive")
    return result


def load_settings(path: str | Path) -> Settings:
    config_path = Path(path)
    if not config_path.is_file():
        raise ConfigurationError(f"Config file not found: {config_path}")
    with config_path.open("rb") as handle:
        raw = tomllib.load(handle)

    mt5_raw = raw.get("mt5", {})
    market_raw = raw.get("market", {})
    storage_raw = raw.get("storage", {})
    symbol = str(market_raw.get("symbol", "XAUUSD")).strip()
    timeframes = tuple(str(item).upper() for item in market_raw.get("timeframes", DEFAULT_COUNTS))
    counts_raw = market_raw.get("candle_counts", DEFAULT_COUNTS)
    counts = {tf: _positive_int(counts_raw.get(tf, DEFAULT_COUNTS.get(tf, 500)), f"candle_counts.{tf}") for tf in timeframes}
    if not symbol:
        raise ConfigurationError("market.symbol cannot be empty")

    login_raw = os.getenv("MT5_LOGIN", "").strip()
    login = _positive_int(login_raw, "MT5_LOGIN") if login_raw else None
    return Settings(
        market=MarketSettings(
            symbol=symbol,
            timeframes=timeframes,
            candle_counts=counts,
            tick_window_seconds=_positive_int(market_raw.get("tick_window_seconds", 60), "tick_window_seconds"),
            history_days=_positive_int(market_raw.get("history_days", 90), "history_days"),
            history_limit=_positive_int(market_raw.get("history_limit", 200), "history_limit"),
        ),
        storage=StorageSettings(
            root=Path(storage_raw.get("root", "data")),
            archive_snapshots=bool(storage_raw.get("archive_snapshots", True)),
            append_history=bool(storage_raw.get("append_history", True)),
        ),
        credentials=Credentials(
            login=login,
            password=os.getenv("MT5_PASSWORD") or None,
            server=os.getenv("MT5_SERVER") or None,
            terminal_path=(
                os.getenv("MT5_TERMINAL_PATH")
                or str(mt5_raw.get("terminal_path", "")).strip()
                or None
            ),
        ),
    )
