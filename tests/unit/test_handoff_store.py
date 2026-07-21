import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from mt5_market_engine.handoff.store import HandoffStore


class HandoffStoreTests(unittest.TestCase):
    def test_persists_prompt_and_moves_completed_record(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = HandoffStore(Path(directory))
            pending = store.enqueue(
                {
                    "dispatch_id": "dispatch-1",
                    "dispatch_type": "EVENT",
                    "prompt": "test prompt",
                }
            )
            self.assertTrue(pending.is_file())
            self.assertEqual(store.latest_prompt_path.read_text(encoding="utf-8"), "test prompt")
            destination = store.complete(
                pending,
                "SENT",
                datetime(2026, 7, 21, tzinfo=timezone.utc),
                {"transport": "test"},
            )
            self.assertFalse(pending.exists())
            self.assertTrue(destination.is_file())
            self.assertEqual(store.read_record(destination)["delivery"]["status"], "SENT")

    def test_dry_run_and_live_outboxes_are_isolated(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            live = HandoffStore(root, "live")
            dry_run = HandoffStore(root, "dry_run")
            live.enqueue({"dispatch_id": "live-1", "prompt": "live"})
            dry_run.enqueue({"dispatch_id": "dry-1", "prompt": "dry"})
            self.assertEqual([path.stem for path in live.pending()], ["live-1"])
            self.assertEqual([path.stem for path in dry_run.pending()], ["dry-1"])


if __name__ == "__main__":
    unittest.main()
