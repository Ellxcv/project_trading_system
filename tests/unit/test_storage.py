from datetime import datetime, timezone
import json
from pathlib import Path
import tempfile
import unittest

from mt5_market_engine.config import StorageSettings
from mt5_market_engine.models import MarketSnapshot, SnapshotMeta
from mt5_market_engine.storage import SnapshotStore


class StorageTests(unittest.TestCase):
    def test_writes_latest_archive_and_jsonl(self) -> None:
        snapshot = MarketSnapshot(
            meta=SnapshotMeta("sample", "1.0.0", "0.1.0", datetime.now(timezone.utc), "XAUUSD"),
            symbol_specification={}, current_tick={}, tick_summary={}, candles={}, account={}
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            store = SnapshotStore(StorageSettings(root=root))
            latest = store.save_accepted(snapshot)
            parsed = json.loads(latest.read_text(encoding="utf-8"))
            self.assertEqual(parsed["meta"]["snapshot_id"], "sample")
            self.assertTrue((root / "snapshots" / "archive" / "sample.json").is_file())
            self.assertEqual(len((root / "snapshots" / "history.jsonl").read_text().splitlines()), 1)


if __name__ == "__main__":
    unittest.main()

