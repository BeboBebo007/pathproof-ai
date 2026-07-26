from __future__ import annotations

import argparse
import json
import sqlite3


def main() -> None:
    parser = argparse.ArgumentParser(prog="pathproof")
    parser.add_argument("--db", default="pathproof.db")

    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("runs-list")

    show = sub.add_parser("runs-show")
    show.add_argument("run_id")

    args = parser.parse_args()

    with sqlite3.connect(args.db) as conn:
        if args.command == "runs-list":
            rows = conn.execute("SELECT run_id, payload FROM runs ORDER BY rowid DESC").fetchall()
            for run_id, payload in rows:
                data = json.loads(payload)
                print(f"{run_id}\t{data.get('agent_name')}\t{data.get('status')}")
        elif args.command == "runs-show":
            row = conn.execute(
                "SELECT payload FROM runs WHERE run_id = ?", (args.run_id,)
            ).fetchone()
            if not row:
                raise SystemExit(f"Run not found: {args.run_id}")
            print(json.dumps(json.loads(row[0]), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
