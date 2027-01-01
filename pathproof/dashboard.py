"""Generate a private, static, read-only local dashboard."""
import argparse
import html
import json
import sqlite3
from contextlib import closing
from pathlib import Path


def render_dashboard(db):
    uri = Path(db).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as conn:
        rows = conn.execute("SELECT run_id, payload FROM runs ORDER BY rowid DESC LIMIT 100").fetchall()
    cells = []
    for run_id, payload in rows:
        data = json.loads(payload)
        status = str(data.get("status", "unknown"))
        color = {"completed": "ok", "failed": "bad", "blocked": "bad"}.get(status, "neutral")
        cells.append("<tr><td>" + html.escape(str(run_id)) + "</td><td>" +
                     html.escape(str(data.get("agent_name", ""))) + "</td><td class='" +
                     color + "'>" + html.escape(status) + "</td></tr>")
    return """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>PathProof local dashboard</title><style>
body{font:16px system-ui;background:#101827;color:#e5e7eb;padding:24px;max-width:1000px;margin:auto}
h1{color:#e8bc65}table{width:100%;border-collapse:collapse;background:#1e293b}
td,th{text-align:left;padding:12px;border-bottom:1px solid #475569;overflow-wrap:anywhere}
.ok{color:#86efac}.bad{color:#fca5a5}.neutral{color:#cbd5e1}
</style></head><body><h1>PathProof</h1><p>Local run overview · latest 100 records</p>
<p>Run status is not a verified outcome or security certification.</p>
<table><thead><tr><th>Run ID</th><th>Agent</th><th>Run status</th></tr></thead><tbody>""" + "".join(cells) + "</tbody></table></body></html>"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="pathproof.db")
    parser.add_argument("--output", default="pathproof-dashboard.html")
    args = parser.parse_args()
    try:
        page = render_dashboard(args.db)
        with Path(args.output).open("x", encoding="utf-8") as out:
            out.write(page)
    except (OSError, sqlite3.Error, ValueError) as exc:
        parser.exit(1, f"Dashboard generation failed: {type(exc).__name__}\n")
    print(args.output)


if __name__ == "__main__":
    main()
