import unittest

from mt5_market_engine.config import ChatGPTHandoffSettings
from mt5_market_engine.handoff.payload import build_handoff_payload, build_prompt


def layer(timeframe: str) -> dict:
    return {
        "timeframe": timeframe,
        "trend": "BULLISH",
        "structure_phase": "CONFIRMED",
        "last_event": {"id": f"{timeframe}-BOS", "type": "BOS"},
        "recent_swings": [{"id": f"swing-{index}"} for index in range(8)],
        "recent_events": [{"id": f"event-{index}"} for index in range(8)],
        "protected_history": [{"id": f"protected-{index}"} for index in range(8)],
        "recent_raw_pivots": [{"id": f"raw-{index}"} for index in range(20)],
    }


class HandoffPayloadTests(unittest.TestCase):
    def setUp(self) -> None:
        self.analysis = {
            "analysis_meta": {"snapshot_id": "snapshot-1"},
            "market_identity": {"symbol": "GOLD.i#"},
            "volatility": {"regime": "NORMAL"},
            "structure": {
                "higher_timeframe": layer("H4"),
                "external": layer("H1"),
                "internal": layer("M15"),
                "short_term": layer("M5"),
                "micro": layer("M1"),
                "higher_external_alignment": "MIXED",
                "current_leg": "BULLISH",
            },
            "momentum": {
                "direction": "BULLISH",
                "displacement_events": [{"id": index} for index in range(8)],
            },
            "trend_health": {"status": "WEAKENING"},
            "directional_score": {"total": 3.9},
            "market_state": {"current": "BULLISH_CONTINUATION"},
            "warning": {"action": "NO_RESTRICTION"},
            "confirmation": {"action": "NO_TRANSITION"},
            "reasons": ["reason"],
            "invalidations": [],
            "execution": {"orders_allowed": False},
        }

    def test_focused_payload_limits_history_and_excludes_unselected_fields(self) -> None:
        settings = ChatGPTHandoffSettings(
            include_recent_pivots=3,
            include_recent_events=2,
        )
        payload = build_handoff_payload(self.analysis, settings)
        short_term = payload["structure"]["short_term"]
        self.assertEqual(len(short_term["recent_swings"]), 3)
        self.assertEqual(len(short_term["recent_events"]), 2)
        self.assertNotIn("protected_history", short_term)
        self.assertNotIn("recent_raw_pivots", short_term)
        self.assertNotIn("execution", payload)

    def test_full_analysis_mode_preserves_analysis(self) -> None:
        settings = ChatGPTHandoffSettings(payload_mode="full_analysis")
        payload = build_handoff_payload(self.analysis, settings)
        self.assertEqual(payload["analysis"], self.analysis)

    def test_prompt_is_self_contained_and_analysis_only(self) -> None:
        prompt = build_prompt(
            "dispatch-1",
            "EVENT",
            "2026-07-21T06:00:00+00:00",
            ["structure.short_term.trend"],
            [{"field": "structure.short_term.trend", "previous": "BULLISH", "current": "BEARISH"}],
            {"market_state": {"current": "BULLISH_PULLBACK"}},
        )
        self.assertIn("dispatch-1", prompt)
        self.assertIn("ANALYSIS_ONLY", prompt)
        self.assertIn("Respond in Indonesian", prompt)


if __name__ == "__main__":
    unittest.main()
