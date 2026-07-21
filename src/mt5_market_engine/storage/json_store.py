from __future__ import annotations

from datetime import datetime
import json
import os
from pathlib import Path
import tempfile
from typing import Any

from ..config import StorageSettings
from ..models import MarketSnapshot


def json_default(value: Any) -> str:
    if isinstance(value, datetime):
        return value.isoformat()
    raise TypeError(f"Cannot serialize {type(value).__name__}")


class SnapshotStore:
    def __init__(self, settings: StorageSettings) -> None:
        self.root = settings.root
        self.archive_snapshots = settings.archive_snapshots
        self.append_history = settings.append_history
        self.raw_dir = self.root / "raw"
        self.snapshot_dir = self.root / "snapshots"
        self.rejected_dir = self.root / "rejected"
        for directory in (self.raw_dir, self.snapshot_dir, self.rejected_dir):
            directory.mkdir(parents=True, exist_ok=True)

    def _write_json(self, path: Path, value: Any) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, delete=False, suffix=".tmp"
        ) as handle:
            json.dump(value, handle, default=json_default, ensure_ascii=False, indent=2)
            handle.write("\n")
            temporary = Path(handle.name)
        os.replace(temporary, path)

    def save_raw(self, snapshot: MarketSnapshot) -> Path:
        path = self.raw_dir / f"{snapshot.meta.snapshot_id}.json"
        self._write_json(path, snapshot.to_dict())
        return path

    def save_accepted(self, snapshot: MarketSnapshot) -> Path:
        data = snapshot.to_dict()
        latest = self.snapshot_dir / "latest.json"
        self._write_json(latest, data)
        if self.archive_snapshots:
            self._write_json(
                self.snapshot_dir / "archive" / f"{snapshot.meta.snapshot_id}.json", data
            )
        if self.append_history:
            history = self.snapshot_dir / "history.jsonl"
            history.parent.mkdir(parents=True, exist_ok=True)
            with history.open("a", encoding="utf-8", newline="\n") as handle:
                handle.write(
                    json.dumps(
                        data, default=json_default, ensure_ascii=False, separators=(",", ":")
                    )
                )
                handle.write("\n")
        return latest

    def save_rejected(self, snapshot: MarketSnapshot, errors: list[str]) -> Path:
        payload = {"validation_errors": errors, "snapshot": snapshot.to_dict()}
        path = self.rejected_dir / f"{snapshot.meta.snapshot_id}.json"
        self._write_json(path, payload)
        return path
