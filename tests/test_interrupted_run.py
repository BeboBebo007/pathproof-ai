from pathproof import AgentMonitor, JsonStorage


def test_recover_unclosed_run(tmp_path):
    store = JsonStorage(tmp_path)
    run = AgentMonitor("audit", storage=store).run("task")
    run.record_step("first")
    reopened = JsonStorage(tmp_path)
    assert reopened.get_run(run.run_id) is None
    events = reopened.recover_events(run.run_id)
    assert [e["event_type"] for e in events] == ["run_started", "step_completed"]
    assert events == [e.to_dict() for e in run.run.events]
