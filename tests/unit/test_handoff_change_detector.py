import unittest
from datetime import datetime, timedelta, timezone

from mt5_market_engine.handoff.change_detector import decide_dispatch, material_projection


NOW = datetime(2026, 7, 21, 6, 0, tzinfo=timezone.utc)


def analysis() -> dict:
    layer = {
        "trend": "BULLISH",
        "structure_phase": "CONFIRMED",
        "current_leg": "BULLISH",
        "transition_pending": None,
        "protected_status": "SAFE",
        "protected_broken": False,
        "retest_status": "HELD",
        "failed_breakout": False,
        "last_event": {
            "id": "M5-BOS-1",
            "type": "BOS",
            "direction": "BULLISH",
            "timestamp_utc": "2026-07-21T05:55:00+00:00",
        },
        "latest_event": None,
    }
    return {
        "volatility": {"regime": "NORMAL"},
        "structure": {
            "higher_timeframe": layer.copy(),
            "external": layer.copy(),
            "internal": layer.copy(),
            "short_term": layer.copy(),
            "micro": layer.copy(),
            "higher_external_alignment": "ALIGNED",
            "current_leg": "BULLISH",
        },
        "momentum": {
            "direction": "BULLISH",
            "closed_candle_direction": "BULLISH",
            "strength": "STRONG",
        },
        "trend_health": {"status": "HEALTHY"},
        "directional_score": {"classification": "WEAK_BULLISH_PRESSURE", "total": 3.1},
        "market_state": {
            "current": "BULLISH_CONTINUATION",
            "raw_candidate": "BULLISH_CONTINUATION",
        },
        "warning": {
            "active": False,
            "direction": None,
            "severity": "NONE",
            "action": "NO_RESTRICTION",
        },
        "confirmation": {
            "transition_confirmed": False,
            "direction": None,
            "action": "NO_TRANSITION",
        },
    }


class HandoffChangeDetectorTests(unittest.TestCase):
    def test_first_context_is_an_event(self) -> None:
        decision = decide_dispatch(analysis(), {}, NOW, heartbeat_minutes=15)
        self.assertEqual(decision.dispatch_type, "EVENT")
        self.assertEqual(decision.triggers, ["INITIAL_CONTEXT"])

    def test_numeric_score_noise_does_not_trigger_an_event(self) -> None:
        first = analysis()
        projection = material_projection(first)
        initial = decide_dispatch(first, {}, NOW, heartbeat_minutes=15)
        state = {
            "last_material_projection": projection,
            "last_material_fingerprint": initial.fingerprint,
            "last_successful_dispatch_at_utc": NOW.isoformat(),
        }
        changed = analysis()
        changed["directional_score"]["total"] = 3.4
        decision = decide_dispatch(changed, state, NOW + timedelta(minutes=5), heartbeat_minutes=15)
        self.assertIsNone(decision.dispatch_type)

    def test_material_change_is_an_event(self) -> None:
        first = analysis()
        initial = decide_dispatch(first, {}, NOW, heartbeat_minutes=15)
        state = {
            "last_material_projection": initial.projection,
            "last_material_fingerprint": initial.fingerprint,
            "last_successful_dispatch_at_utc": NOW.isoformat(),
        }
        changed = analysis()
        changed["structure"]["short_term"]["trend"] = "BEARISH"
        decision = decide_dispatch(changed, state, NOW + timedelta(minutes=1), heartbeat_minutes=15)
        self.assertEqual(decision.dispatch_type, "EVENT")
        self.assertIn("structure.short_term.trend", decision.triggers)

    def test_heartbeat_waits_fifteen_minutes_and_pending_suppresses_it(self) -> None:
        current = analysis()
        initial = decide_dispatch(current, {}, NOW, heartbeat_minutes=15)
        state = {
            "last_material_projection": initial.projection,
            "last_material_fingerprint": initial.fingerprint,
            "last_successful_dispatch_at_utc": NOW.isoformat(),
        }
        before = decide_dispatch(current, state, NOW + timedelta(minutes=14), heartbeat_minutes=15)
        self.assertIsNone(before.dispatch_type)
        due = decide_dispatch(current, state, NOW + timedelta(minutes=15), heartbeat_minutes=15)
        self.assertEqual(due.dispatch_type, "HEARTBEAT")
        suppressed = decide_dispatch(
            current,
            state,
            NOW + timedelta(minutes=15),
            heartbeat_minutes=15,
            has_pending=True,
        )
        self.assertIsNone(suppressed.dispatch_type)


if __name__ == "__main__":
    unittest.main()
