"""Automated first-use check; not a human usability study."""
import json
import subprocess
import sys
import time
from pathlib import Path

start = time.monotonic()
result = subprocess.run([sys.executable, "examples/local_dashboard_demo.py"],
                        check=True, capture_output=True, text=True)
page = Path(result.stdout.strip().splitlines()[-1])
assert page.is_file()
assert "PathProof" in page.read_text(encoding="utf-8")
db = page.parent / "demo.db"
rows = subprocess.run([sys.executable, "-m", "pathproof.cli", "--db", str(db),
                       "runs-list", "--json"], check=True, capture_output=True, text=True)
records = json.loads(rows.stdout)
assert len(records) == 1
assert records[0]["agent_name"] == "demo"
elapsed = time.monotonic() - start
print(f"First-use smoke test passed in {elapsed:.3f}s (excluding installation)")
assert elapsed < 300
