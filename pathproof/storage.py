from __future__ import annotations

import json
import os
import tempfile
import sqlite3
import re
from contextlib import contextmanager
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


def _atomic_json(path: Path, data: dict) -> None:
    fd, temporary = tempfile.mkstemp(prefix=".pathproof-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def _safe_id(value: str) -> None:
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", value):
        raise ValueError("Invalid storage identifier.")


class JsonStorage(MemoryStorage):
    def __init__(self, directory: str | Path):
        super().__init__()
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)

    def save_event(self, event: AgentEvent) -> None:
        _safe_id(event.run_id)
        _safe_id(event.event_id)
        if type(event.sequence_number) is not int or event.sequence_number < 1:
            raise ValueError("Invalid event sequence.")
        # Persist individual events independently of the final run snapshot.
        directory = self.directory / "events" / event.run_id
        directory.mkdir(parents=True, exist_ok=True)
        _atomic_json(directory / f"{event.sequence_number:020d}-{event.event_id}.json", event.to_dict())
        super().save_event(event)

    def recover_events(self, run_id: str) -> list[dict]:
        """Read persisted events, without claiming an interrupted run completed."""
        _safe_id(run_id)
        directory = self.directory / "events" / run_id
        events = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(directory.glob("*.json"))]
        if any(e["run_id"] != run_id or e["sequence_number"] != i
               for i, e in enumerate(events, 1)):
            raise ValueError("Incomplete or inconsistent event journal.")
        return events

    def save_run(self, run: AgentRun) -> None:
        _safe_id(run.run_id)
        path = self.directory / f"{run.run_id}.json"
        _atomic_json(path, run.to_dict())
        super().save_run(run)

    def save_evaluation(self, result: EvaluationResult) -> None:
        _safe_id(result.run_id)
        path = self.directory / f"{result.run_id}.evaluation.json"
        _atomic_json(path, result.to_dict())
        super().save_evaluation(result)

    def get_run(self, run_id: str) -> dict | None:
        _safe_id(run_id)
        path = self.directory / f"{run_id}.json"
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None


class SQLiteStorage:
    def __init__(self, path: str | Path = "pathproof.db"):
        self.path = str(path)
        self._init_db()

    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(self.path)
        try:
            with conn:
                yield conn
        finally:
            conn.close()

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


    def recover_events(self, run_id: str) -> list[dict]:
        """Recover a contiguous persisted prefix, not proof of completion."""
        _safe_id(run_id)
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT event_id, payload FROM events WHERE run_id = ?", (run_id,)
            ).fetchall()
        events = []
        for event_id, payload in rows:
            event = json.loads(payload)
            if (event["run_id"] != run_id or event["event_id"] != event_id
                    or type(event["sequence_number"]) is not int):
                raise ValueError("Inconsistent event journal.")
            events.append(event)
        events.sort(key=lambda e: e["sequence_number"])
        if any(e["sequence_number"] != i for i, e in enumerate(events, 1)):
            raise ValueError("Incomplete or inconsistent event journal.")
        return events
