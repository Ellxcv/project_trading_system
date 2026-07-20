class MarketEngineError(Exception):
    """Base exception for expected application failures."""


class ConfigurationError(MarketEngineError):
    """Configuration is missing or invalid."""


class MT5UnavailableError(MarketEngineError):
    """The MetaTrader5 Python package or terminal is unavailable."""


class CollectionError(MarketEngineError):
    """MT5 returned incomplete or invalid data."""


class SnapshotValidationError(MarketEngineError):
    """A snapshot failed integrity validation."""

    def __init__(self, errors: list[str]) -> None:
        self.errors = errors
        super().__init__("; ".join(errors))

