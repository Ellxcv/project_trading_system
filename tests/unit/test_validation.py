from datetime import datetime, timedelta, timezone
import unittest

from mt5_market_engine.models import MarketSnapshot, SnapshotMeta
from mt5_market_engine.validation import validate_snapshot


NOW = datetime(2026, 7, 21, 3, 15, 30, tzinfo=timezone.utc)


def candle(timestamp: datetime) -> dict:
    return {
        "timestamp_utc": timestamp,
        "open": 2400.0,
        "high": 2402.0,
        "low": 2399.0,
        "close": 2401.0,
        "tick_volume": 10,
        "real_volume": 0,
        "spread": 20,
    }


def snapshot() -> MarketSnapshot:
    return MarketSnapshot(
        meta=SnapshotMeta(
            "test",
            "1.1.0",
            "0.2.0",
            NOW,
            "XAUUSD",
            collected_at_server=NOW,
        ),
        symbol_specification={"point": 0.01},
        current_tick={
            "time_utc": NOW,
            "bid": 2400.0,
            "ask": 2400.2,
            "spread_price": 0.2,
        },
        tick_summary={},
        candles={
            "M1": {
                "closed_candles": [
                    candle(NOW - timedelta(minutes=2)),
                    candle(NOW - timedelta(minutes=1)),
                ],
                "forming_candle": candle(NOW.replace(second=0)),
            }
        },
        account={},
    )


class SnapshotValidationTests(unittest.TestCase):
    def test_accepts_valid_snapshot(self) -> None:
        self.assertEqual(validate_snapshot(snapshot(), "XAUUSD"), [])

    def test_rejects_duplicate_candles_and_crossed_tick(self) -> None:
        value = snapshot()
        duplicate = value.candles["M1"]["closed_candles"][0]
        value.candles["M1"]["closed_candles"] = [duplicate, duplicate.copy()]
        value.current_tick["ask"] = 2399.0
        errors = validate_snapshot(value, "XAUUSD")
        self.assertTrue(any("duplicate" in error for error in errors))
        self.assertTrue(any("below bid" in error for error in errors))

    def test_rejects_unnormalized_future_broker_timestamp(self) -> None:
        value = snapshot()
        value.current_tick["time_utc"] = NOW + timedelta(hours=3)
        errors = validate_snapshot(value, "XAUUSD")
        self.assertTrue(any("broker UTC offset" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
