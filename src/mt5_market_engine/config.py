from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import os
import tomllib

from .exceptions import ConfigurationError


DEFAULT_COUNTS = {"D1": 200, "H4": 400, "H1": 750, "M15": 1000, "M5": 1500, "M1": 2000}
DEFAULT_PIVOTS = {
    "M1": (10, 10),
    "M5": (6, 6),
    "M15": (3, 3),
    "H1": (5, 5),
    "H4": (3, 3),
}


@dataclass(frozen=True, slots=True)
class MarketSettings:
    symbol: str = "XAUUSD"
    timeframes: tuple[str, ...] = ("D1", "H4", "H1", "M15", "M5", "M1")
    candle_counts: dict[str, int] = field(default_factory=lambda: DEFAULT_COUNTS.copy())
    tick_window_seconds: int = 60
    history_days: int = 90
    history_limit: int = 200
    broker_utc_offset_minutes: int = 0


@dataclass(frozen=True, slots=True)
class StorageSettings:
    root: Path = Path("data")
    archive_snapshots: bool = True
    append_history: bool = True


@dataclass(frozen=True, slots=True)
class FeatureSettings:
    atr_period: int = 14
    volatility_lookback: int = 100
    volatility_low_percentile: float = 0.25
    volatility_high_percentile: float = 0.75
    volatility_extreme_percentile: float = 0.90
    momentum_lookback: int = 5
    acceleration_lookback: int = 5
    efficiency_lookback: int = 10
    displacement_window: int = 5
    displacement_body_ratio: float = 0.65
    displacement_atr_ratio: float = 1.20
    velocity_strong_atr: float = 1.0


@dataclass(frozen=True, slots=True)
class PivotSettings:
    left_bars: int
    right_bars: int


def default_pivot_settings() -> dict[str, PivotSettings]:
    return {
        timeframe: PivotSettings(left_bars=values[0], right_bars=values[1])
        for timeframe, values in DEFAULT_PIVOTS.items()
    }


@dataclass(frozen=True, slots=True)
class StructureSettings:
    external_timeframe: str = "H1"
    context_timeframe: str = "H4"
    internal_timeframe: str = "M15"
    momentum_timeframe: str = "M5"
    execution_timeframe: str = "M1"
    pivots: dict[str, PivotSettings] = field(default_factory=default_pivot_settings)
    prominence_enabled: bool = True
    min_prominence_atr: float = 0.50
    break_buffer_atr: float = 0.05
    break_buffer_ticks: int = 2
    equal_tolerance_atr: float = 0.03
    equal_tolerance_ticks: int = 5
    protected_warning_atr: float = 1.0
    retest_max_bars: int = 12

    def pivot_for(self, timeframe: str) -> PivotSettings:
        normalized = timeframe.upper()
        if normalized not in self.pivots:
            raise ConfigurationError(f"No pivot configuration for timeframe {normalized}")
        return self.pivots[normalized]


@dataclass(frozen=True, slots=True)
class EngineSettings:
    transition_entry_score: float = 5.0
    transition_exit_score: float = 1.0
    transition_persistence_bars: int = 3
    recovery_persistence_bars: int = 2
    warning_pressure_count: int = 2
    confirmation_momentum_bars: int = 2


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
    features: FeatureSettings = field(default_factory=FeatureSettings)
    structure: StructureSettings = field(default_factory=StructureSettings)
    engine: EngineSettings = field(default_factory=EngineSettings)


def _positive_int(value: object, name: str) -> int:
    try:
        result = int(value)  # type: ignore[arg-type]
    except (TypeError, ValueError) as exc:
        raise ConfigurationError(f"{name} must be an integer") from exc
    if result <= 0:
        raise ConfigurationError(f"{name} must be positive")
    return result


def _number(value: object, name: str, minimum: float | None = None) -> float:
    try:
        result = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError) as exc:
        raise ConfigurationError(f"{name} must be numeric") from exc
    if minimum is not None and result < minimum:
        raise ConfigurationError(f"{name} must be >= {minimum}")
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
    feature_raw = raw.get("features", {})
    structure_raw = raw.get("structure", {})
    pivots_raw = structure_raw.get("pivots", {})
    engine_raw = raw.get("engine", {})
    symbol = str(market_raw.get("symbol", "XAUUSD")).strip()
    timeframes = tuple(str(item).upper() for item in market_raw.get("timeframes", DEFAULT_COUNTS))
    counts_raw = market_raw.get("candle_counts", DEFAULT_COUNTS)
    counts = {
        tf: _positive_int(counts_raw.get(tf, DEFAULT_COUNTS.get(tf, 500)), f"candle_counts.{tf}")
        for tf in timeframes
    }
    if not symbol:
        raise ConfigurationError("market.symbol cannot be empty")

    login_raw = os.getenv("MT5_LOGIN", "").strip()
    login = _positive_int(login_raw, "MT5_LOGIN") if login_raw else None
    pivot_settings: dict[str, PivotSettings] = {}
    for timeframe, defaults in DEFAULT_PIVOTS.items():
        pivot_raw = pivots_raw.get(timeframe, {})
        pivot_settings[timeframe] = PivotSettings(
            left_bars=_positive_int(
                pivot_raw.get("left_bars", defaults[0]),
                f"structure.pivots.{timeframe}.left_bars",
            ),
            right_bars=_positive_int(
                pivot_raw.get("right_bars", defaults[1]),
                f"structure.pivots.{timeframe}.right_bars",
            ),
        )
    return Settings(
        market=MarketSettings(
            symbol=symbol,
            timeframes=timeframes,
            candle_counts=counts,
            tick_window_seconds=_positive_int(
                market_raw.get("tick_window_seconds", 60), "tick_window_seconds"
            ),
            history_days=_positive_int(market_raw.get("history_days", 90), "history_days"),
            history_limit=_positive_int(market_raw.get("history_limit", 200), "history_limit"),
            broker_utc_offset_minutes=int(market_raw.get("broker_utc_offset_minutes", 0)),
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
        features=FeatureSettings(
            atr_period=_positive_int(feature_raw.get("atr_period", 14), "features.atr_period"),
            volatility_lookback=_positive_int(
                feature_raw.get("volatility_lookback", 100), "features.volatility_lookback"
            ),
            volatility_low_percentile=_number(
                feature_raw.get("volatility_low_percentile", 0.25),
                "features.volatility_low_percentile",
                0.0,
            ),
            volatility_high_percentile=_number(
                feature_raw.get("volatility_high_percentile", 0.75),
                "features.volatility_high_percentile",
                0.0,
            ),
            volatility_extreme_percentile=_number(
                feature_raw.get("volatility_extreme_percentile", 0.90),
                "features.volatility_extreme_percentile",
                0.0,
            ),
            momentum_lookback=_positive_int(
                feature_raw.get("momentum_lookback", 5), "features.momentum_lookback"
            ),
            acceleration_lookback=_positive_int(
                feature_raw.get("acceleration_lookback", 5), "features.acceleration_lookback"
            ),
            efficiency_lookback=_positive_int(
                feature_raw.get("efficiency_lookback", 10), "features.efficiency_lookback"
            ),
            displacement_window=_positive_int(
                feature_raw.get("displacement_window", 5), "features.displacement_window"
            ),
            displacement_body_ratio=_number(
                feature_raw.get("displacement_body_ratio", 0.65),
                "features.displacement_body_ratio",
                0.0,
            ),
            displacement_atr_ratio=_number(
                feature_raw.get("displacement_atr_ratio", 1.20),
                "features.displacement_atr_ratio",
                0.0,
            ),
            velocity_strong_atr=_number(
                feature_raw.get("velocity_strong_atr", 1.0),
                "features.velocity_strong_atr",
                0.0,
            ),
        ),
        structure=StructureSettings(
            external_timeframe=str(structure_raw.get("external_timeframe", "H1")).upper(),
            context_timeframe=str(structure_raw.get("context_timeframe", "H4")).upper(),
            internal_timeframe=str(structure_raw.get("internal_timeframe", "M15")).upper(),
            momentum_timeframe=str(structure_raw.get("momentum_timeframe", "M5")).upper(),
            execution_timeframe=str(structure_raw.get("execution_timeframe", "M1")).upper(),
            pivots=pivot_settings,
            prominence_enabled=bool(structure_raw.get("prominence_enabled", True)),
            min_prominence_atr=_number(
                structure_raw.get("min_prominence_atr", 0.50),
                "structure.min_prominence_atr",
                0.0,
            ),
            break_buffer_atr=_number(
                structure_raw.get("break_buffer_atr", 0.05),
                "structure.break_buffer_atr",
                0.0,
            ),
            break_buffer_ticks=_positive_int(
                structure_raw.get("break_buffer_ticks", 2),
                "structure.break_buffer_ticks",
            ),
            equal_tolerance_atr=_number(
                structure_raw.get("equal_tolerance_atr", 0.03),
                "structure.equal_tolerance_atr",
                0.0,
            ),
            equal_tolerance_ticks=_positive_int(
                structure_raw.get("equal_tolerance_ticks", 5),
                "structure.equal_tolerance_ticks",
            ),
            protected_warning_atr=_number(
                structure_raw.get("protected_warning_atr", 1.0),
                "structure.protected_warning_atr",
                0.0,
            ),
            retest_max_bars=_positive_int(
                structure_raw.get("retest_max_bars", 12),
                "structure.retest_max_bars",
            ),
        ),
        engine=EngineSettings(
            transition_entry_score=_number(
                engine_raw.get("transition_entry_score", 5.0),
                "engine.transition_entry_score",
                0.0,
            ),
            transition_exit_score=_number(
                engine_raw.get("transition_exit_score", 1.0),
                "engine.transition_exit_score",
                0.0,
            ),
            transition_persistence_bars=_positive_int(
                engine_raw.get("transition_persistence_bars", 3),
                "engine.transition_persistence_bars",
            ),
            recovery_persistence_bars=_positive_int(
                engine_raw.get("recovery_persistence_bars", 2),
                "engine.recovery_persistence_bars",
            ),
            warning_pressure_count=_positive_int(
                engine_raw.get("warning_pressure_count", 2), "engine.warning_pressure_count"
            ),
            confirmation_momentum_bars=_positive_int(
                engine_raw.get("confirmation_momentum_bars", 2),
                "engine.confirmation_momentum_bars",
            ),
        ),
    )
