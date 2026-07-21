import unittest

from mt5_market_engine.config import EngineSettings
from mt5_market_engine.engine.confirmation import detect_confirmation
from mt5_market_engine.engine.warnings import detect_early_warning


class WarningConfirmationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.settings = EngineSettings()
        self.external = {
            "trend": "BULLISH",
            "protected_status": "THREATENED",
            "protected_broken": False,
        }
        self.internal = {
            "trend": "BEARISH",
            "last_event": {"direction": "BEARISH", "type": "BOS"},
            "retest_status": "NOT_RETESTED",
        }
        self.momentum = {
            "direction": "BEARISH",
            "velocity_atr": -1.2,
            "bearish_displacement_count": 2,
            "bullish_displacement_count": 0,
            "recent_normalized_changes": [-0.2, -0.3, -0.1],
        }
        self.health = {"status": "WEAKENING"}
        self.score = {"total": -6.0}

    def test_warning_disables_old_trend_without_confirming_reversal(self) -> None:
        warning = detect_early_warning(
            self.external,
            self.internal,
            self.momentum,
            self.health,
            self.score,
            self.settings,
        )
        confirmation = detect_confirmation(
            warning,
            self.external,
            self.internal,
            self.momentum,
            self.score,
            self.settings,
        )
        self.assertTrue(warning["active"])
        self.assertEqual(warning["action"], "DISABLE_NEW_BUYS")
        self.assertFalse(confirmation["transition_confirmed"])
        self.assertEqual(confirmation["action"], "WAIT_FOR_BEARISH_CONFIRMATION")

    def test_confirmation_requires_retest_or_protected_break(self) -> None:
        warning = detect_early_warning(
            self.external,
            self.internal,
            self.momentum,
            self.health,
            self.score,
            self.settings,
        )
        self.internal["retest_status"] = "HELD"
        confirmation = detect_confirmation(
            warning,
            self.external,
            self.internal,
            self.momentum,
            self.score,
            self.settings,
        )
        self.assertTrue(confirmation["transition_confirmed"])
        self.assertEqual(confirmation["action"], "ALLOW_SELL_SETUP")


if __name__ == "__main__":
    unittest.main()
