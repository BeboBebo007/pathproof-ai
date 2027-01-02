import json
import sqlite3

import pytest

from pathproof.journal import journal_checkpoint, recover_verified_events
from pathproof.storage import SQLiteStorage, JsonStorage


@pytest.mark.parametrize("backend", ["sqlite", "json"])
def test_verified_recovery_rejects_truncation(tmp_path, backend):
    events = [{"run_id": "r", "event_id": f"e{i}", "sequence_number": i}
              for i in (1, 2)]
    key = b"k" * 32
    checkpoint = journal_checkpoint(events, key=key, run_id="r")
    if backend == "sqlite":
        path = tmp_path / "events.db"
        storage = SQLiteStorage(path)
        with sqlite3.connect(path) as conn:
            for event in events:
                conn.execute("INSERT INTO events VALUES (?, ?, ?)",
                             (event["event_id"], "r", json.dumps(event)))
    else:
        storage = JsonStorage(tmp_path)
        directory = tmp_path / "events" / "r"
        directory.mkdir(parents=True)
        for event in events:
            (directory / f'{event["sequence_number"]:020d}-{event["event_id"]}.json').write_text(json.dumps(event), encoding="utf-8")
    assert recover_verified_events(storage, "r", checkpoint=checkpoint, key=key) == events
    if backend == "sqlite":
        with sqlite3.connect(path) as conn:
            conn.execute("DELETE FROM events WHERE event_id = 'e2'")
    else:
        (directory / "00000000000000000002-e2.json").unlink()
    assert storage.recover_events("r") == events[:1]
    with pytest.raises(ValueError):
        recover_verified_events(storage, "r", checkpoint=checkpoint, key=key)
