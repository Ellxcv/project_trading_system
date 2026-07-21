from datetime import datetime, timedelta, timezone
import unittest

from mt5_market_engine.config import FeatureSettings, PivotSettings, StructureSettings
from mt5_market_engine.features.structure import analyze_structure


def scenario_candles() -> list[dict]:
    closes = [
        102,
        105,
        100,
        105,
        103,
        98,
        95,
        91,
        94,
        99,
        97,
        101,
        97,
        95,
        90,
        88,
        92,
        94,
        91,
        95,
        92,
        88,
        85,
        90,
        87,
        84,
        79,
        74,
        72,
        70,
    ]
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    return [
        {
            "timestamp_utc": start + timedelta(minutes=index),
            "open": close,
            "high": close + 0.2,
            "low": close - 0.2,
            "close": close,
            "tick_volume": 100,
            "real_volume": 0,
            "spread": 1,
        }
        for index, close in enumerate(closes)
    ]


class SequentialStructureTests(unittest.TestCase):
    def setUp(self) -> None:
        self.settings = StructureSettings(
            pivots={"M1": PivotSettings(left_bars=1, right_bars=1)},
            prominence_enabled=False,
            break_buffer_atr=0.0,
            equal_tolerance_atr=0.0,
            retest_max_bars=5,
        )
        self.result = analyze_structure(
            scenario_candles(),
            FeatureSettings(atr_period=2),
            self.settings,
            "M1",
        )

    def test_pivot_records_pivot_and_confirmation_time(self) -> None:
        pivot = self.result["recent_swings"][0]
        self.assertNotEqual(pivot["pivot_time"], pivot["confirmed_at"])
        self.assertEqual(pivot["confirmed_at_index"], pivot["index"] + 1)

    def test_choch_is_followed_by_confirming_bos(self) -> None:
        breaks = [
            event for event in self.result["recent_events"] if event["type"] in {"BOS", "CHOCH"}
        ]
        self.assertTrue(any(event["type"] == "CHOCH" for event in breaks))
        self.assertTrue(
            any(event["type"] == "BOS" and event["reversal_confirmation"] for event in breaks)
        )

    def test_broken_protected_swing_is_archived_and_replaced(self) -> None:
        self.assertTrue(
            any(item["status"] == "BROKEN" for item in self.result["protected_history"])
        )
        self.assertEqual(self.result["protected_swing"]["status"], "ACTIVE")
        self.assertEqual(self.result["protected_swing"]["kind"], "HIGH")

    def test_choch_remains_transition_until_same_direction_bos(self) -> None:
        before_confirmation = analyze_structure(
            scenario_candles()[:25],
            FeatureSettings(atr_period=2),
            self.settings,
            "M1",
        )
        self.assertEqual(before_confirmation["last_event"]["type"], "CHOCH")
        self.assertEqual(before_confirmation["transition_pending"], "BEARISH")
        self.assertEqual(before_confirmation["structure_phase"], "TRANSITION")
        self.assertIsNone(before_confirmation["protected_swing"])

        self.assertIsNone(self.result["transition_pending"])
        self.assertEqual(self.result["structure_phase"], "CONFIRMED")


if __name__ == "__main__":
    unittest.main()
