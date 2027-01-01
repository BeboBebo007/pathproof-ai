"""Create a synthetic local run and dashboard in a fresh directory."""
from pathlib import Path
from tempfile import mkdtemp
from pathproof import AgentMonitor, SQLiteStorage
from pathproof.dashboard import render_dashboard


def main():
    directory = Path(mkdtemp(prefix="pathproof-demo-"))
    db = directory / "demo.db"
    with AgentMonitor("demo", storage=SQLiteStorage(str(db))).run("Local example") as run:
        run.record_output({"answer": "demo"}, success=True)
    page = directory / "dashboard.html"
    page.write_text(render_dashboard(db), encoding="utf-8")
    print(page)


if __name__ == "__main__":
    main()
