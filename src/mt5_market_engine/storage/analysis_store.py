from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any

from ..config import StorageSettings
from .json_store import SnapshotStore, json_default


def _safe_symbol(symbol: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", symbol)


class AnalysisStore(SnapshotStore):
    def __init__(self, settings: StorageSettings) -> None:
        super().__init__(settings)
        self.analysis_dir = self.root / "analysis"
        self.state_dir = self.analysis_dir / "state"
        self.analysis_dir.mkdir(parents=True, exist_ok=True)
        self.state_dir.mkdir(parents=True, exist_ok=True)

    def load_state(self, symbol: str) -> dict[str, Any] | None:
        path = self.state_dir / f"{_safe_symbol(symbol)}.json"
        if not path.is_file():
            return None
        with path.open("r", encoding="utf-8") as handle:
            state = json.load(handle)
        if state.get("state_schema_version") != "1.1.0":
            return None
        return state

    def save_analysis(
        self, symbol: str, snapshot_id: str, analysis: dict[str, Any], state: dict[str, Any]
    ) -> Path:
        state_path = self.state_dir / f"{_safe_symbol(symbol)}.json"
        previous_snapshot_id = None
        if state_path.is_file():
            with state_path.open("r", encoding="utf-8") as handle:
                previous_snapshot_id = json.load(handle).get("last_snapshot_id")
        duplicate_snapshot = previous_snapshot_id == snapshot_id
        state["state_schema_version"] = "1.1.0"
        state["last_snapshot_id"] = snapshot_id
        latest = self.analysis_dir / "latest.json"
        self._write_json(latest, analysis)
        self._write_json(state_path, state)
        if self.archive_snapshots:
            self._write_json(self.analysis_dir / "archive" / f"{snapshot_id}.json", analysis)
        if self.append_history and not duplicate_snapshot:
            history = self.analysis_dir / "history.jsonl"
            with history.open("a", encoding="utf-8", newline="\n") as handle:
                handle.write(
                    json.dumps(
                        analysis,
                        default=json_default,
                        ensure_ascii=False,
                        separators=(",", ":"),
                    )
                )
                handle.write("\n")
        return latest

    def save_replay(self, snapshot_id: str, report: dict[str, Any]) -> Path:
        path = self.analysis_dir / "replay" / f"{snapshot_id}.json"
        self._write_json(path, report)
        return path
