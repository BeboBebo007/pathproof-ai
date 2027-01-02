import json
import sqlite3

import pytest

from pathproof.storage import SQLiteStorage


@pytest.mark.parametrize("sequences,valid", [([], True), ([2, 1], True),
                                             ([1, 3], False), ([1, 1], False)])
def test_sqlite_recover_prefix(tmp_path, sequences, valid):
    path = tmp_path / "events.db"
    SQLiteStorage(path)
    with sqlite3.connect(path) as conn:
        for i, seq in enumerate(sequences):
            event_id = f"e{i}"
            payload = json.dumps({"run_id": "r", "event_id": event_id,
                                  "sequence_number": seq})
            conn.execute("INSERT INTO events VALUES (?, ?, ?)", (event_id, "r", payload))
    storage = SQLiteStorage(path)
    if valid:
        assert [e["sequence_number"] for e in storage.recover_events("r")] == sorted(sequences)
    else:
        with pytest.raises(ValueError):
            storage.recover_events("r")
