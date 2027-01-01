from datetime import datetime, timezone
from dataclasses import replace
import pytest
from pathproof.models import AgentEvent, AgentRun, EventType
from pathproof.evaluator import evaluate_run
from pathproof.policy import Policy
from pathproof.storage import JsonStorage


def test_long_failure_trace():
    now = datetime.now(timezone.utc)
    run = AgentRun("stress", "agent", "1", "test", now)
    for i in range(5000):
        run.events.append(AgentEvent(f"f{i}", "stress", EventType.TOOL_FAILED, now, 2*i+1, name="read"))
        run.events.append(AgentEvent(f"r{i}", "stress", EventType.TOOL_REQUESTED, now, 2*i+2, name="read"))
    result = evaluate_run(run, Policy())
    assert result.metrics["events"] == 10000
    assert sum(f.code == "F009" for f in result.detected_failures) == 5000


@pytest.mark.parametrize("bad", ["../outside", "a/b", "a\\b", "C:outside", ".."])
def test_storage_rejects_unsafe_ids(tmp_path, bad):
    storage = JsonStorage(tmp_path)
    now = datetime.now(timezone.utc)
    event = AgentEvent("event", "run", EventType.RUN_STARTED, now, 1)
    with pytest.raises(ValueError):
        storage.save_event(replace(event, run_id=bad))
    with pytest.raises(ValueError):
        storage.save_event(replace(event, event_id=bad))
    with pytest.raises(ValueError):
        storage.save_run(AgentRun(bad, "agent", "1", "test", now))
