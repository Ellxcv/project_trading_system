from datetime import datetime, timezone
import unittest

from mt5_market_engine.config import Credentials, MarketSettings, Settings, StorageSettings
from mt5_market_engine.engine.replay import _snapshot_at


class ReplayTests(unittest.TestCase):
    def test_replay_snapshot_excludes_bars_not_closed_at_evaluation_time(self) -> None:
        old = datetime(2026, 1, 1, tzinfo=timezone.utc)
        evaluation = datetime(2026, 1, 10, 12, tzinfo=timezone.utc)
        future = datetime(2026, 1, 10, 13, tzinfo=timezone.utc)

        def candle(timestamp: datetime) -> dict:
            return {
                "timestamp_utc": timestamp,
                "open": 100.0,
                "high": 101.0,
                "low": 99.0,
                "close": 100.0,
            }

        snapshot = {
            "meta": {"snapshot_id": "source"},
            "symbol_specification": {"point": 0.01},
            "candles": {
                timeframe: {
                    "closed_candles": [candle(old), candle(future)],
                    "forming_candle": None,
                }
                for timeframe in ("D1", "H4", "H1", "M15", "M5", "M1")
            },
        }
        settings = Settings(
            market=MarketSettings(broker_utc_offset_minutes=180),
            storage=StorageSettings(),
            credentials=Credentials(),
        )
        replay = _snapshot_at(snapshot, settings, evaluation, 100.0)

        for candle_set in replay["candles"].values():
            self.assertEqual(len(candle_set["closed_candles"]), 1)
        self.assertEqual(replay["tick_summary"]["status"], "REPLAY_NO_TICK_DATA")
        self.assertEqual(replay["meta"]["collected_at_server"].utcoffset().total_seconds(), 10800)


if __name__ == "__main__":
    unittest.main()
