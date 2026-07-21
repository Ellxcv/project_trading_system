from datetime import datetime, timedelta, timezone
import unittest

from mt5_market_engine.config import PivotSettings, StructureSettings
from mt5_market_engine.features.swings import accept_pivot, classify_pivot, detect_raw_pivots


def point(direction: int, price: float) -> dict:
    return {"direction": direction, "price": price}


class EAStructureParityTests(unittest.TestCase):
    def test_acceptance_filter_matches_weaker_consecutive_high_rule(self) -> None:
        accepted = [point(1, 100.0)]
        weaker = {"direction": 1, "price": 99.0, "passed_prominence_filter": True}
        stronger = {"direction": 1, "price": 101.0, "passed_prominence_filter": True}
        self.assertEqual(accept_pivot(weaker, accepted)[0], False)
        self.assertEqual(accept_pivot(stronger, accepted)[0], True)

    def test_equal_newer_high_confirms_like_ea_right_bar_rule(self) -> None:
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        highs = [1.0, 3.0, 3.0]
        candles = [
            {
                "timestamp_utc": start + timedelta(minutes=index),
                "high": high,
                "low": 0.0,
            }
            for index, high in enumerate(highs)
        ]
        pivots = detect_raw_pivots(
            candles,
            [1.0, 1.0, 1.0],
            PivotSettings(1, 1),
            StructureSettings(pivots={"M1": PivotSettings(1, 1)}, prominence_enabled=False),
            "M1",
        )
        self.assertEqual(len(pivots), 1)
        self.assertEqual(pivots[0]["kind"], "HIGH")
        self.assertEqual(pivots[0]["confirmed_at_index"], 2)

    def test_classifies_hh_with_ea_a_b_c_d_e_rule(self) -> None:
        accepted = [point(1, 100), point(-1, 90), point(1, 110), point(-1, 100)]
        label, code = classify_pivot(point(1, 120), accepted, 0.0)
        self.assertEqual((label, code), ("HH", 2))

    def test_classifies_hl_with_ea_a_b_c_d_e_rule(self) -> None:
        accepted = [point(-1, 80), point(1, 120), point(-1, 90), point(1, 110)]
        label, code = classify_pivot(point(-1, 100), accepted, 0.0)
        self.assertEqual((label, code), ("HL", 1))

    def test_classifies_lh_with_ea_a_b_c_d_e_rule(self) -> None:
        accepted = [point(1, 120), point(-1, 80), point(1, 110), point(-1, 90)]
        label, code = classify_pivot(point(1, 100), accepted, 0.0)
        self.assertEqual((label, code), ("LH", -1))

    def test_classifies_ll_with_ea_a_b_c_d_e_rule(self) -> None:
        accepted = [point(-1, 100), point(1, 110), point(-1, 90), point(1, 100)]
        label, code = classify_pivot(point(-1, 80), accepted, 0.0)
        self.assertEqual((label, code), ("LL", -2))

    def test_equal_high_uses_configured_tolerance(self) -> None:
        accepted = [point(1, 100.0)]
        label, code = classify_pivot(point(1, 100.02), accepted, 0.05)
        self.assertEqual((label, code), ("EH", 3))


if __name__ == "__main__":
    unittest.main()
