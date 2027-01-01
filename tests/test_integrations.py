import pytest
from pathproof import AgentMonitor
from pathproof.integrations import observe_external_step


@pytest.mark.parametrize("framework", ["openai-agents", "langgraph", "opentelemetry"])
def test_external_observation(framework):
    with AgentMonitor("test").run("task") as run:
        observe_external_step(run, framework, "external-step")
        event = run.run.events[-1]
        assert event.metadata["external_framework"] == framework
        assert event.metadata["observation_only"] is True


def test_unknown_framework():
    with AgentMonitor("test").run("task") as run:
        with pytest.raises(ValueError):
            observe_external_step(run, "unknown", "step")
