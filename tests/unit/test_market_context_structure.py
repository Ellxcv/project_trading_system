import unittest

from mt5_market_engine.engine.market_context_engine import _structure_summary


class MarketContextStructureTests(unittest.TestCase):
    def test_summary_exposes_m5_short_term_as_separate_layer(self) -> None:
        context = {"timeframe": "H4", "trend": "BULLISH"}
        external = {"timeframe": "H1", "trend": "BULLISH"}
        internal = {"timeframe": "M15", "trend": "BULLISH", "current_leg": "BEARISH"}
        short_term = {"timeframe": "M5", "trend": "BEARISH"}
        micro = {"timeframe": "M1", "trend": "BEARISH"}

        summary = _structure_summary(context, external, internal, short_term, micro)

        self.assertIs(summary["short_term"], short_term)
        self.assertEqual(summary["short_term"]["timeframe"], "M5")
        self.assertEqual(summary["micro"]["timeframe"], "M1")
        self.assertEqual(summary["higher_external_alignment"], "ALIGNED")
        self.assertEqual(summary["current_leg"], "BEARISH_PULLBACK")


if __name__ == "__main__":
    unittest.main()
