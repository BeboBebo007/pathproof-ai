import json
import sqlite3
import subprocess
import sys


def invoke(db, *args):
    return subprocess.run([sys.executable, "-m", "pathproof.cli", "--db", str(db), *args],
                          capture_output=True, text=True)


def test_missing_database_is_not_created(tmp_path):
    db = tmp_path / "missing.db"
    result = invoke(db, "runs-list")
    assert result.returncode == 1
    assert not db.exists()


def test_cli_listing_and_show(tmp_path):
    db = tmp_path / "demo #.db"
    with sqlite3.connect(db) as conn:
        conn.execute("CREATE TABLE runs (run_id TEXT, payload TEXT)")
        conn.execute("INSERT INTO runs VALUES (?, ?)", ("r1", json.dumps({"agent_name": "demo", "status": "completed"})))
    result = invoke(db, "runs-list", "--json", "--limit", "1")
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout)[0]["run_id"] == "r1"
    assert json.loads(invoke(db, "runs-show", "r1").stdout)["agent_name"] == "demo"
    assert invoke(db, "runs-show", "absent").returncode != 0
    assert invoke(db, "runs-list", "--limit", "0").returncode != 0
