from __future__ import annotations

from datetime import datetime, timedelta, timezone
import logging
import re
import time
from typing import Any
from uuid import uuid4

from ..collectors import collect_snapshot
from ..config import Settings
from ..engine import analyze_market_context
from ..exceptions import MarketEngineError, SnapshotValidationError
from ..mt5 import MT5Connection
from ..storage import AnalysisStore, SnapshotStore
from ..validation import validate_snapshot
from .browser import BrowserAutomationError, BrowserBusyError, ChatGPTWebSender
from .change_detector import DispatchDecision, decide_dispatch
from .payload import build_handoff_payload, build_prompt
from .store import HandoffStore


LOGGER = logging.getLogger(__name__)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _parse_utc(value: Any) -> datetime | None:
    if not value:
        return None
    parsed = datetime.fromisoformat(str(value))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _safe_dispatch_part(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", value).strip("_") or "market"


def _dispatch_id(analysis: dict[str, Any], dispatch_type: str, now: datetime) -> str:
    symbol = _safe_dispatch_part(str(analysis.get("market_identity", {}).get("symbol", "market")))
    stamp = now.astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"{symbol}-{stamp}-{dispatch_type}-{uuid4().hex[:8]}"


def _market_data_is_fresh(analysis: dict[str, Any], settings: Settings, now: datetime) -> bool:
    last_bar = _parse_utc(analysis.get("analysis_meta", {}).get("last_closed_momentum_bar"))
    if last_bar is None:
        return False
    age = now.astimezone(timezone.utc) - last_bar
    return (
        timedelta(0)
        <= age
        <= timedelta(minutes=settings.chatgpt_handoff.maximum_market_data_age_minutes)
    )


def collect_and_analyze(settings: Settings) -> tuple[dict[str, Any], dict[str, Any]]:
    snapshot_store = SnapshotStore(settings.storage)
    analysis_store = AnalysisStore(settings.storage)
    with MT5Connection(settings.credentials) as mt5:
        snapshot = collect_snapshot(mt5, settings)
    snapshot_store.save_raw(snapshot)
    errors = validate_snapshot(snapshot, settings.market.symbol)
    if errors:
        rejected = snapshot_store.save_rejected(snapshot, errors)
        raise SnapshotValidationError(errors + [f"Rejected snapshot: {rejected}"])
    snapshot_store.save_accepted(snapshot)
    snapshot_data = snapshot.to_dict()
    previous_state = analysis_store.load_state(settings.market.symbol)
    analysis, engine_state = analyze_market_context(snapshot_data, settings, previous_state)
    analysis_store.save_analysis(
        settings.market.symbol,
        str(snapshot.meta.snapshot_id),
        analysis,
        engine_state,
    )
    return analysis, snapshot_data


class WebWatchService:
    def __init__(
        self,
        settings: Settings,
        dry_run: bool = False,
        sender: ChatGPTWebSender | None = None,
    ) -> None:
        self.settings = settings
        self.dry_run = dry_run
        self.store = HandoffStore(settings.storage.root, "dry_run" if dry_run else "live")
        self.sender = sender

    def _enqueue(
        self,
        decision: DispatchDecision,
        analysis: dict[str, Any],
        snapshot: dict[str, Any],
        now: datetime,
        state: dict[str, Any],
    ) -> None:
        if decision.dispatch_type is None:
            return
        dispatch_id = _dispatch_id(analysis, decision.dispatch_type, now)
        context = build_handoff_payload(analysis, self.settings.chatgpt_handoff, snapshot)
        prompt = build_prompt(
            dispatch_id,
            decision.dispatch_type,
            now.isoformat(),
            decision.triggers,
            decision.changes,
            context,
        )
        if len(prompt) > self.settings.chatgpt_handoff.maximum_prompt_characters:
            raise MarketEngineError(
                f"ChatGPT prompt has {len(prompt)} characters, exceeding configured maximum "
                f"{self.settings.chatgpt_handoff.maximum_prompt_characters}"
            )
        record = {
            "dispatch_id": dispatch_id,
            "dispatch_type": decision.dispatch_type,
            "created_at_utc": now,
            "snapshot_id": analysis.get("analysis_meta", {}).get("snapshot_id"),
            "triggers": decision.triggers,
            "changes": decision.changes,
            "payload": context,
            "prompt": prompt,
        }
        path = self.store.enqueue(record)
        state["last_material_projection"] = decision.projection
        state["last_material_fingerprint"] = decision.fingerprint
        self.store.save_state(state)
        print(f"ChatGPT prompt queued: {path} | type={decision.dispatch_type}")

    def _rotation_due(self, state: dict[str, Any], now: datetime) -> bool:
        started = _parse_utc(state.get("active_chat_started_at_utc"))
        messages = int(state.get("active_chat_messages", 0))
        if not state.get("active_chat_url") or started is None:
            return True
        return (
            now - started >= timedelta(minutes=self.settings.chatgpt_handoff.chat_rotation_minutes)
            or messages >= self.settings.chatgpt_handoff.max_messages_per_chat
        )

    def _send_one(self, now: datetime) -> None:
        pending = self.store.pending()
        if not pending:
            return
        state = self.store.load_state()
        last_sent = _parse_utc(state.get("last_successful_dispatch_at_utc"))
        if last_sent is not None and now - last_sent < timedelta(
            seconds=self.settings.chatgpt_handoff.minimum_send_interval_seconds
        ):
            return
        path = pending[0]
        record = self.store.read_record(path)
        if self.dry_run:
            destination = self.store.complete(
                path,
                "SENT",
                now,
                {"transport": "dry-run", "response_captured": False},
            )
            state["last_successful_dispatch_at_utc"] = now.isoformat()
            self.store.save_state(state)
            print(f"Dry-run prompt accepted: {destination}")
            return
        if self.sender is None:
            self.sender = ChatGPTWebSender(self.settings.chatgpt_handoff)
        rotate = self._rotation_due(state, now)
        try:
            result = self.sender.send(
                str(record["prompt"]),
                str(record["dispatch_id"]),
                state.get("active_chat_url"),
                rotate,
            )
        except BrowserBusyError as exc:
            LOGGER.info("ChatGPT browser busy; prompt remains pending: %s", exc)
            return
        except BrowserAutomationError as exc:
            LOGGER.error("ChatGPT browser unavailable; prompt remains pending: %s", exc)
            return

        destination = self.store.complete(path, result.status, now, result.details)
        if result.status == "SENT":
            if rotate:
                state["active_chat_started_at_utc"] = now.isoformat()
                state["active_chat_messages"] = 0
            state["active_chat_url"] = result.conversation_url
            state["active_chat_messages"] = int(state.get("active_chat_messages", 0)) + 1
            state["last_successful_dispatch_at_utc"] = now.isoformat()
            self.store.save_state(state)
        print(f"ChatGPT prompt delivery: {destination} | status={result.status}")

    def run_once(self, now: datetime | None = None) -> dict[str, Any]:
        evaluation_time = now or _utc_now()
        analysis, snapshot = collect_and_analyze(self.settings)
        state = self.store.load_state()
        if _market_data_is_fresh(analysis, self.settings, evaluation_time):
            decision = decide_dispatch(
                analysis,
                state,
                evaluation_time,
                self.settings.chatgpt_handoff.heartbeat_minutes,
                bool(self.store.pending()),
            )
            self._enqueue(decision, analysis, snapshot, evaluation_time, state)
        else:
            LOGGER.info("Market data is stale; ChatGPT dispatch skipped")
        self._send_one(evaluation_time)
        return analysis

    def run_forever(self) -> None:
        try:
            while True:
                started = time.monotonic()
                try:
                    analysis = self.run_once()
                    print(
                        "Web watch cycle complete | "
                        f"state={analysis['market_state']['current']} | "
                        f"warning={analysis['warning']['action']}"
                    )
                except (MarketEngineError, OSError, ValueError) as exc:
                    LOGGER.error("Web watch cycle failed: %s", exc)
                elapsed = time.monotonic() - started
                time.sleep(max(1.0, self.settings.chatgpt_handoff.poll_seconds - elapsed))
        except KeyboardInterrupt:
            print("Web watch stopped.")
        finally:
            if self.sender is not None:
                self.sender.close()
