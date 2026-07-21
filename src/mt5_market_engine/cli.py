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
from .engine import analyze_market_context, replay_market_context
from .exceptions import MarketEngineError, SnapshotValidationError
from .handoff.browser import ChatGPTWebSender
from .handoff.service import WebWatchService
from .mt5 import MT5Connection
from .storage import AnalysisStore, SnapshotStore
from .utils.logging import configure_logging
from .validation import validate_snapshot

LOGGER = logging.getLogger(__name__)


def _parse_datetime_fields(data: dict[str, Any]) -> dict[str, Any]:
    meta = data.get("meta", {})
    for field in ("collected_at_utc", "collected_at_server"):
        if isinstance(meta.get(field), str):
            meta[field] = datetime.fromisoformat(meta[field])
    tick = data.get("current_tick", {})
    for field in ("time_utc", "time_server"):
        if isinstance(tick.get(field), str):
            tick[field] = datetime.fromisoformat(tick[field])
    for candle_set in data.get("candles", {}).values():
        for candle in candle_set.get("closed_candles", []):
            for field in ("timestamp_utc", "timestamp_server"):
                if isinstance(candle.get(field), str):
                    candle[field] = datetime.fromisoformat(candle[field])
        forming = candle_set.get("forming_candle")
        if forming:
            for field in ("timestamp_utc", "timestamp_server"):
                if isinstance(forming.get(field), str):
                    forming[field] = datetime.fromisoformat(forming[field])
    return data


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Collect, validate, and analyze MT5 market context"
    )
    parser.add_argument("--verbose", action="store_true")
    subparsers = parser.add_subparsers(dest="command", required=True)

    for name in ("check", "snapshot"):
        sub = subparsers.add_parser(name)
        sub.add_argument("--config", default="config/active.toml")

    validate = subparsers.add_parser("validate")
    validate.add_argument("path", type=Path)
    validate.add_argument("--symbol")

    analyze = subparsers.add_parser("analyze")
    analyze.add_argument("--config", default="config/active.toml")
    analyze.add_argument("--snapshot", type=Path, default=Path("data/snapshots/latest.json"))
    analyze.add_argument("--stateless", action="store_true")

    replay = subparsers.add_parser("replay")
    replay.add_argument("--config", default="config/active.toml")
    replay.add_argument("--snapshot", type=Path, default=Path("data/snapshots/latest.json"))
    replay.add_argument("--bars", type=int, default=50)

    web_login = subparsers.add_parser("web-login")
    web_login.add_argument("--config", default="config/active.toml")

    web_watch = subparsers.add_parser("web-watch")
    web_watch.add_argument("--config", default="config/active.toml")
    web_watch.add_argument("--dry-run", action="store_true")
    web_watch.add_argument("--once", action="store_true")
    return parser


def run_check(config_path: str) -> int:
    settings = load_settings(config_path)
    configure_logging(settings.storage.root)
    with MT5Connection(settings.credentials) as mt5:
        terminal = mt5.terminal_info()
        account = mt5.account_info()
        if terminal is None or account is None:
            raise MarketEngineError(f"MT5 check failed: {mt5.last_error()}")
        print(
            f"MT5 connected | terminal={terminal.name} | server={account.server} | login={account.login}"
        )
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


def run_analyze(config_path: str, snapshot_path: Path, stateless: bool) -> int:
    settings = load_settings(config_path)
    configure_logging(settings.storage.root)
    with snapshot_path.open("r", encoding="utf-8") as handle:
        snapshot = _parse_datetime_fields(json.load(handle))
    errors = validate_snapshot(snapshot, settings.market.symbol)
    if errors:
        raise SnapshotValidationError(errors)
    store = AnalysisStore(settings.storage)
    previous_state = None if stateless else store.load_state(settings.market.symbol)
    analysis, state = analyze_market_context(snapshot, settings, previous_state)
    if stateless:
        print(json.dumps(analysis, default=str, ensure_ascii=False, indent=2))
        return 0
    path = store.save_analysis(
        settings.market.symbol,
        str(snapshot["meta"]["snapshot_id"]),
        analysis,
        state,
    )
    market_state = analysis["market_state"]["current"]
    score = analysis["directional_score"]["total"]
    warning = analysis["warning"]["action"]
    print(f"Analysis accepted: {path} | state={market_state} | score={score:.2f} | {warning}")
    return 0


def run_replay(config_path: str, snapshot_path: Path, bars: int) -> int:
    if bars <= 0:
        raise ValueError("--bars must be positive")
    settings = load_settings(config_path)
    configure_logging(settings.storage.root)
    with snapshot_path.open("r", encoding="utf-8") as handle:
        snapshot = _parse_datetime_fields(json.load(handle))
    errors = validate_snapshot(snapshot, settings.market.symbol)
    if errors:
        raise SnapshotValidationError(errors)
    report = replay_market_context(snapshot, settings, bars)
    store = AnalysisStore(settings.storage)
    path = store.save_replay(str(snapshot["meta"]["snapshot_id"]), report)
    print(
        f"Replay complete: {path} | processed={report['processed_bars']} "
        f"| skipped={len(report['skipped_bars'])}"
    )
    return 0


def run_web_login(config_path: str) -> int:
    settings = load_settings(config_path)
    configure_logging(settings.storage.root)
    with ChatGPTWebSender(settings.chatgpt_handoff) as sender:
        sender.login()
    print("ChatGPT browser profile ready.")
    return 0


def run_web_watch(config_path: str, dry_run: bool, once: bool) -> int:
    settings = load_settings(config_path)
    configure_logging(settings.storage.root)
    service = WebWatchService(settings, dry_run=dry_run)
    if once:
        analysis = service.run_once()
        print(
            "Web watch cycle complete | "
            f"state={analysis['market_state']['current']} | "
            f"warning={analysis['warning']['action']}"
        )
        if service.sender is not None:
            service.sender.close()
        return 0
    service.run_forever()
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
        if args.command == "analyze":
            return run_analyze(args.config, args.snapshot, args.stateless)
        if args.command == "replay":
            return run_replay(args.config, args.snapshot, args.bars)
        if args.command == "web-login":
            return run_web_login(args.config)
        if args.command == "web-watch":
            return run_web_watch(args.config, args.dry_run, args.once)
    except (MarketEngineError, OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 2
