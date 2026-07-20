from __future__ import annotations

import argparse
from datetime import datetime
import json
import logging
from pathlib import Path
import sys
from typing import Any

from .collectors import collect_snapshot
from .config import load_settings
from .exceptions import MarketEngineError, SnapshotValidationError
from .mt5 import MT5Connection
from .storage import SnapshotStore
from .utils.logging import configure_logging
from .validation import validate_snapshot

LOGGER = logging.getLogger(__name__)


def _parse_datetime_fields(data: dict[str, Any]) -> dict[str, Any]:
    meta = data.get("meta", {})
    if isinstance(meta.get("collected_at_utc"), str):
        meta["collected_at_utc"] = datetime.fromisoformat(meta["collected_at_utc"])
    for candle_set in data.get("candles", {}).values():
        for candle in candle_set.get("closed_candles", []):
            if isinstance(candle.get("timestamp_utc"), str):
                candle["timestamp_utc"] = datetime.fromisoformat(candle["timestamp_utc"])
        forming = candle_set.get("forming_candle")
        if forming and isinstance(forming.get("timestamp_utc"), str):
            forming["timestamp_utc"] = datetime.fromisoformat(forming["timestamp_utc"])
    return data


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Collect and validate MT5 market snapshots")
    parser.add_argument("--verbose", action="store_true")
    subparsers = parser.add_subparsers(dest="command", required=True)

    for name in ("check", "snapshot"):
        sub = subparsers.add_parser(name)
        sub.add_argument("--config", default="config/active.toml")

    validate = subparsers.add_parser("validate")
    validate.add_argument("path", type=Path)
    validate.add_argument("--symbol")
    return parser


def run_check(config_path: str) -> int:
    settings = load_settings(config_path)
    configure_logging(settings.storage.root)
    with MT5Connection(settings.credentials) as mt5:
        terminal = mt5.terminal_info()
        account = mt5.account_info()
        if terminal is None or account is None:
            raise MarketEngineError(f"MT5 check failed: {mt5.last_error()}")
        print(f"MT5 connected | terminal={terminal.name} | server={account.server} | login={account.login}")
    return 0


def run_snapshot(config_path: str, verbose: bool) -> int:
    settings = load_settings(config_path)
    configure_logging(settings.storage.root, verbose)
    store = SnapshotStore(settings.storage)
    with MT5Connection(settings.credentials) as mt5:
        snapshot = collect_snapshot(mt5, settings)
    raw_path = store.save_raw(snapshot)
    errors = validate_snapshot(snapshot, settings.market.symbol)
    if errors:
        rejected_path = store.save_rejected(snapshot, errors)
        raise SnapshotValidationError(errors + [f"Rejected snapshot: {rejected_path}"])
    latest = store.save_accepted(snapshot)
    LOGGER.info("Raw snapshot: %s", raw_path)
    print(f"Snapshot accepted: {latest}")
    return 0


def run_validate(path: Path, symbol: str | None) -> int:
    with path.open("r", encoding="utf-8") as handle:
        data = _parse_datetime_fields(json.load(handle))
    errors = validate_snapshot(data, symbol)
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1
    print(f"Snapshot valid: {path}")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        if args.command == "check":
            return run_check(args.config)
        if args.command == "snapshot":
            return run_snapshot(args.config, args.verbose)
        if args.command == "validate":
            return run_validate(args.path, args.symbol)
    except (MarketEngineError, OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 2

