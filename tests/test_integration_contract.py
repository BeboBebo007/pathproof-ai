import pytest
from pathproof import AgentMonitor
from pathproof.integrations import observe_external_step

@pytest.mark.parametrize("framework", ["openai-agents", "langgraph", "opentelemetry"])
def test_common_observation_contract(framework):
    with AgentMonitor("contract").run("test") as run:
        observe_external_step(run, framework, "external", completed=False)
        observe_external_step(run, framework, "external")
        events = run.run.events[-2:]
        assert [e.event_type.value for e in events] == ["external_step_started", "external_step_completed"]
        assert all(e.metadata["external_framework"] == framework for e in events)
        assert all(e.metadata["observation_only"] is True for e in events)
    report = run.evaluate()
    assert report.metrics["external_steps"] == 1
    assert report.metrics["steps"] == 0
