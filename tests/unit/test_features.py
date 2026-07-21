from datetime import datetime, timedelta, timezone
import unittest

from mt5_market_engine.config import FeatureSettings, PivotSettings, StructureSettings
from mt5_market_engine.features.momentum import calculate_momentum
from mt5_market_engine.features.structure import analyze_structure


START = datetime(2026, 1, 1, tzinfo=timezone.utc)


def candles_from_closes(closes: list[float]) -> list[dict]:
    result = []
    for index, close in enumerate(closes):
        result.append(
            {
                "timestamp_utc": START + timedelta(minutes=index),
                "open": close - 0.05,
                "high": close + 0.20,
                "low": close - 0.20,
                "close": close,
                "tick_volume": 100,
                "real_volume": 0,
                "spread": 20,
            }
        )
    return result


class FeatureTests(unittest.TestCase):
    def test_detects_explicit_higher_high_and_higher_low_labels(self) -> None:
        closes = [
            100,
            99,
            98,
            99,
            101,
            103,
            102,
            101,
            100,
            102,
            104,
            106,
            105,
            104,
            103,
            105,
            107,
            109,
            108,
            107,
            106,
            108,
            110,
            112,
        ]
        result = analyze_structure(
            candles_from_closes(closes),
            FeatureSettings(atr_period=3),
            StructureSettings(pivots={"M1": PivotSettings(left_bars=2, right_bars=2)}),
            "M1",
        )
        labels = [swing["label"] for swing in result["recent_swings"]]
        self.assertIn("HH", labels)
        self.assertIn("HL", labels)
        self.assertGreater(
            result["last_swing_high"]["price"], result["previous_swing_high"]["price"]
        )
        self.assertGreater(result["last_swing_low"]["price"], result["previous_swing_low"]["price"])

    def test_detects_strong_actual_momentum(self) -> None:
        candles = candles_from_closes([100 + index * 0.5 for index in range(40)])
        result = calculate_momentum(
            candles,
            {"tick_imbalance": 0.2},
            FeatureSettings(atr_period=5, momentum_lookback=5),
        )
        self.assertEqual(result["direction"], "BULLISH")
        self.assertEqual(result["strength"], "STRONG")
        self.assertGreater(result["velocity_atr"], 1.0)


if __name__ == "__main__":
    unittest.main()
