from __future__ import annotations

from datetime import datetime
import json
import os
from pathlib import Path
import tempfile
from typing import Any

from ..storage.json_store import json_default


class HandoffStore:
    def __init__(self, storage_root: Path, mode: str = "live") -> None:
        if mode not in {"live", "dry_run"}:
            raise ValueError(f"Unsupported handoff store mode: {mode}")
        self.root = storage_root / "chatgpt_handoff" / mode
        self.outbox = self.root / "outbox"
        self.pending_dir = self.outbox / "pending"
        self.sent_dir = self.outbox / "sent"
        self.failed_dir = self.outbox / "failed"
        self.unknown_dir = self.outbox / "unknown"
        self.state_path = self.root / "state.json"
        self.latest_prompt_path = self.root / "latest_prompt.md"
        for directory in (
            self.pending_dir,
            self.sent_dir,
            self.failed_dir,
            self.unknown_dir,
        ):
            directory.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _atomic_text(path: Path, content: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent, delete=False, suffix=".tmp"
        ) as handle:
            handle.write(content)
            temporary = Path(handle.name)
        os.replace(temporary, path)

    def _write_json(self, path: Path, value: Any) -> None:
        content = json.dumps(value, default=json_default, ensure_ascii=False, indent=2) + "\n"
        self._atomic_text(path, content)

    def load_state(self) -> dict[str, Any]:
        if not self.state_path.is_file():
            return {"schema_version": "1.0.0"}
        with self.state_path.open("r", encoding="utf-8") as handle:
            state = json.load(handle)
        if state.get("schema_version") != "1.0.0":
            return {"schema_version": "1.0.0"}
        return state

    def save_state(self, state: dict[str, Any]) -> None:
        state["schema_version"] = "1.0.0"
        self._write_json(self.state_path, state)

    def enqueue(self, record: dict[str, Any]) -> Path:
        dispatch_id = str(record["dispatch_id"])
        path = self.pending_dir / f"{dispatch_id}.json"
        self._write_json(path, record)
        self._atomic_text(self.latest_prompt_path, str(record["prompt"]))
        return path

    def pending(self) -> list[Path]:
        return sorted(self.pending_dir.glob("*.json"), key=lambda path: path.stat().st_mtime)

    def read_record(self, path: Path) -> dict[str, Any]:
        with path.open("r", encoding="utf-8") as handle:
            return json.load(handle)

    def complete(
        self,
        path: Path,
        status: str,
        completed_at_utc: datetime,
        details: dict[str, Any] | None = None,
    ) -> Path:
        destinations = {
            "SENT": self.sent_dir,
            "FAILED": self.failed_dir,
            "UNKNOWN": self.unknown_dir,
        }
        if status not in destinations:
            raise ValueError(f"Unsupported handoff status: {status}")
        record = self.read_record(path)
        record["delivery"] = {
            "status": status,
            "completed_at_utc": completed_at_utc,
            "details": details or {},
        }
        destination = destinations[status] / path.name
        self._write_json(destination, record)
        path.unlink()
        return destination
