import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from mt5_market_engine.config import (
    ChatGPTHandoffSettings,
    Credentials,
    MarketSettings,
    Settings,
    StorageSettings,
)
from mt5_market_engine.exceptions import MarketEngineError
from mt5_market_engine.handoff.change_detector import DispatchDecision
from mt5_market_engine.handoff.service import WebWatchService, _market_data_is_fresh


NOW = datetime(2026, 7, 21, 6, 0, tzinfo=timezone.utc)


def settings(root: Path, maximum_prompt_characters: int = 60000) -> Settings:
    return Settings(
        market=MarketSettings(),
        storage=StorageSettings(root=root),
        credentials=Credentials(),
        chatgpt_handoff=ChatGPTHandoffSettings(
            maximum_market_data_age_minutes=15,
            maximum_prompt_characters=maximum_prompt_characters,
        ),
    )


class HandoffServiceTests(unittest.TestCase):
    def test_market_freshness_uses_last_closed_m5_bar(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            configured = settings(Path(directory))
            fresh = {
                "analysis_meta": {
                    "last_closed_momentum_bar": (NOW - timedelta(minutes=9)).isoformat()
                }
            }
            stale = {
                "analysis_meta": {
                    "last_closed_momentum_bar": (NOW - timedelta(minutes=16)).isoformat()
                }
            }
            self.assertTrue(_market_data_is_fresh(fresh, configured, NOW))
            self.assertFalse(_market_data_is_fresh(stale, configured, NOW))

    def test_oversized_prompt_is_rejected_before_outbox_write(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            configured = settings(Path(directory), maximum_prompt_characters=10)
            service = WebWatchService(configured, dry_run=True)
            decision = DispatchDecision(
                "EVENT",
                ["INITIAL_CONTEXT"],
                [],
                {"market_state": "UNCERTAIN"},
                "fingerprint",
            )
            analysis = {
                "analysis_meta": {"snapshot_id": "snapshot-1"},
                "market_identity": {"symbol": "GOLD.i#"},
                "structure": {},
            }
            with self.assertRaises(MarketEngineError):
                service._enqueue(decision, analysis, {}, NOW, service.store.load_state())
            self.assertEqual(service.store.pending(), [])


if __name__ == "__main__":
    unittest.main()
