from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path
from contextlib import closing


def main() -> None:
    parser = argparse.ArgumentParser(prog="pathproof", description="Inspect local PathProof runs.")
    parser.add_argument("--db", default="pathproof.db", help="SQLite database path")
    sub = parser.add_subparsers(dest="command", required=True)
    listing = sub.add_parser("runs-list", help="List recorded runs")
    listing.add_argument("--json", action="store_true", help="Machine-readable output")
    listing.add_argument("--limit", type=int, default=100)
    show = sub.add_parser("runs-show", help="Show a recorded run")
    show.add_argument("run_id")
    args = parser.parse_args()
    if args.command == "runs-list" and not 1 <= args.limit <= 10000:
        parser.error("--limit must be between 1 and 10000")
    try:
        uri = Path(args.db).resolve().as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as conn:
            if args.command == "runs-list":
                rows = conn.execute("SELECT run_id, payload FROM runs ORDER BY rowid DESC LIMIT ?", (args.limit,)).fetchall()
                data = [{"run_id": run_id, "agent_name": obj.get("agent_name"), "status": obj.get("status")}
                        for run_id, payload in rows for obj in [json.loads(payload)]]
                if args.json:
                    print(json.dumps(data, ensure_ascii=False))
                else:
                    for row in data:
                        print(f"{row['run_id']}\t{row['agent_name']}\t{row['status']}")
            elif args.command == "runs-show":
                row = conn.execute("SELECT payload FROM runs WHERE run_id = ?", (args.run_id,)).fetchone()
                if not row:
                    raise SystemExit(f"Run not found: {args.run_id}")
                print(json.dumps(json.loads(row[0]), indent=2, ensure_ascii=False))
    except (sqlite3.Error, ValueError, OSError) as exc:
        parser.exit(1, f"Cannot read PathProof database: {type(exc).__name__}\n")


if __name__ == "__main__":
    main()
