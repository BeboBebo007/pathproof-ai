import json
import sqlite3
from contextlib import closing
from pathproof.dashboard import render_dashboard


def test_dashboard_escapes_untrusted_names(tmp_path):
    db = tmp_path / "runs.db"
    with closing(sqlite3.connect(db)) as conn:
        with conn:
            conn.execute("CREATE TABLE runs (run_id TEXT, payload TEXT)")
            conn.execute("INSERT INTO runs VALUES (?, ?)", ("r1", json.dumps({
                "agent_name": "<script>alert(1)</script>", "status": "completed"})))
    page = render_dashboard(db)
    assert "&lt;script&gt;" in page
    assert "<script>" not in page
    assert "Content-Security-Policy" in page
    assert "class='ok'" in page
    assert "not a verified outcome" in page
