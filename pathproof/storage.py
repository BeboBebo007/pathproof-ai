from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Protocol

from .models import AgentEvent, AgentRun, EvaluationResult


class Storage(Protocol):
    def save_run(self, run: AgentRun) -> None: ...
    def save_event(self, event: AgentEvent) -> None: ...
    def save_evaluation(self, result: EvaluationResult) -> None: ...
    def get_run(self, run_id: str) -> dict | None: ...


class MemoryStorage:
    def __init__(self):
        self.runs: dict[str, dict] = {}
        self.events: list[dict] = []
        self.evaluations: dict[str, dict] = {}

    def save_run(self, run: AgentRun) -> None:
        self.runs[run.run_id] = run.to_dict()

    def save_event(self, event: AgentEvent) -> None:
        self.events.append(event.to_dict())

    def save_evaluation(self, result: EvaluationResult) -> None:
        self.evaluations[result.run_id] = result.to_dict()

    def get_run(self, run_id: str) -> dict | None:
        return self.runs.get(run_id)


class JsonStorage(MemoryStorage):
    def __init__(self, directory: str | Path):
        super().__init__()
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)

    def save_run(self, run: AgentRun) -> None:
        super().save_run(run)
        path = self.directory / f"{run.run_id}.json"
        path.write_text(json.dumps(run.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")

    def save_evaluation(self, result: EvaluationResult) -> None:
        super().save_evaluation(result)
        path = self.directory / f"{result.run_id}.evaluation.json"
        path.write_text(json.dumps(result.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")


class SQLiteStorage:
    def __init__(self, path: str | Path = "pathproof.db"):
        self.path = str(path)
        self._init_db()

    def _connect(self):
        return sqlite3.connect(self.path)

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS runs (run_id TEXT PRIMARY KEY, payload TEXT NOT NULL)"
            )
            conn.execute(
                "CREATE TABLE IF NOT EXISTS events (event_id TEXT PRIMARY KEY, run_id TEXT NOT NULL, payload TEXT NOT NULL)"
            )
            conn.execute(
                "CREATE TABLE IF NOT EXISTS evaluations (run_id TEXT PRIMARY KEY, payload TEXT NOT NULL)"
            )

    def save_run(self, run: AgentRun) -> None:
        payload = json.dumps(run.to_dict(), ensure_ascii=False)
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO runs(run_id, payload) VALUES (?, ?)",
                (run.run_id, payload),
            )

    def save_event(self, event: AgentEvent) -> None:
        payload = json.dumps(event.to_dict(), ensure_ascii=False)
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO events(event_id, run_id, payload) VALUES (?, ?, ?)",
                (event.event_id, event.run_id, payload),
            )

    def save_evaluation(self, result: EvaluationResult) -> None:
        payload = json.dumps(result.to_dict(), ensure_ascii=False)
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO evaluations(run_id, payload) VALUES (?, ?)",
                (result.run_id, payload),
            )

    def get_run(self, run_id: str) -> dict | None:
        with self._connect() as conn:
            row = conn.execute("SELECT payload FROM runs WHERE run_id = ?", (run_id,)).fetchone()
        return json.loads(row[0]) if row else None
