import unittest

from mt5_market_engine.config import EngineSettings
from mt5_market_engine.engine.hysteresis import apply_hysteresis


class HysteresisTests(unittest.TestCase):
    def test_counts_only_new_closed_bars_before_transition(self) -> None:
        settings = EngineSettings(transition_persistence_bars=3)
        previous = {
            "current_state": "BULLISH_CONTINUATION",
            "candidate_state": None,
            "candidate_count": 0,
            "bars_in_state": 5,
            "last_closed_bar_time": "2026-01-01T00:00:00+00:00",
            "last_score": 3.0,
        }

        output, state = apply_hysteresis(
            "TRANSITION_TO_BEARISH", -6.0, "2026-01-01T00:05:00+00:00", previous, settings
        )
        self.assertEqual(output["current"], "BULLISH_CONTINUATION")
        self.assertEqual(output["candidate_persistence"], 1)

        repeated, state = apply_hysteresis(
            "TRANSITION_TO_BEARISH", -6.0, "2026-01-01T00:05:00+00:00", state, settings
        )
        self.assertEqual(repeated["candidate_persistence"], 1)

        _, state = apply_hysteresis(
            "TRANSITION_TO_BEARISH", -6.0, "2026-01-01T00:10:00+00:00", state, settings
        )
        changed, state = apply_hysteresis(
            "TRANSITION_TO_BEARISH", -6.0, "2026-01-01T00:15:00+00:00", state, settings
        )
        self.assertTrue(changed["changed"])
        self.assertEqual(changed["current"], "TRANSITION_TO_BEARISH")

    def test_routes_direct_opposite_continuation_through_transition(self) -> None:
        settings = EngineSettings(transition_persistence_bars=1)
        previous = {
            "current_state": "BULLISH_CONTINUATION",
            "candidate_state": None,
            "candidate_count": 0,
            "bars_in_state": 5,
            "last_closed_bar_time": "2026-01-01T00:00:00+00:00",
            "last_score": 3.0,
        }
        output, _ = apply_hysteresis(
            "BEARISH_CONTINUATION", -6.0, "2026-01-01T00:05:00+00:00", previous, settings
        )
        self.assertEqual(output["current"], "TRANSITION_TO_BEARISH")


if __name__ == "__main__":
    unittest.main()
