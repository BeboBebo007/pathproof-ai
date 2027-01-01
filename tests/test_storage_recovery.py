import pytest
from pathproof import AgentMonitor, JsonStorage
from pathproof import storage


def test_reopen_completed_run(tmp_path):
    with AgentMonitor("test", storage=JsonStorage(tmp_path)).run("task") as run:
        run.record_output("answer")
    assert JsonStorage(tmp_path).get_run(run.run_id) == run.run.to_dict()


def test_failed_replace_preserves_previous_snapshot(tmp_path, monkeypatch):
    store = JsonStorage(tmp_path)
    with AgentMonitor("test", storage=store).run("task") as run:
        run.record_output("answer")
    previous = store.get_run(run.run_id)
    run.run.task = "changed"
    def fail(*args):
        raise OSError("simulated failure")
    monkeypatch.setattr(storage.os, "replace", fail)
    with pytest.raises(OSError):
        store.save_run(run.run)
    assert JsonStorage(tmp_path).get_run(run.run_id) == previous
    assert not list(tmp_path.glob(".pathproof-*"))
