from __future__ import annotations

from types import ModuleType

from ..config import Credentials
from ..exceptions import MT5UnavailableError


def import_mt5() -> ModuleType:
    try:
        import MetaTrader5 as mt5  # type: ignore[import-not-found]
    except ImportError as exc:
        raise MT5UnavailableError(
            "MetaTrader5 package is not installed. Install the optional 'mt5' dependency "
            "with a supported Python version."
        ) from exc
    return mt5


class MT5Connection:
    def __init__(self, credentials: Credentials) -> None:
        self.credentials = credentials
        self.mt5: ModuleType | None = None

    def __enter__(self) -> ModuleType:
        mt5 = import_mt5()
        kwargs: dict[str, object] = {}
        if self.credentials.login is not None:
            kwargs["login"] = self.credentials.login
        if self.credentials.password:
            kwargs["password"] = self.credentials.password
        if self.credentials.server:
            kwargs["server"] = self.credentials.server

        if self.credentials.terminal_path:
            initialized = mt5.initialize(self.credentials.terminal_path, **kwargs)
        else:
            initialized = mt5.initialize(**kwargs)
        if not initialized:
            raise MT5UnavailableError(f"MT5 initialize failed: {mt5.last_error()}")
        self.mt5 = mt5
        return mt5

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        if self.mt5 is not None:
            self.mt5.shutdown()

