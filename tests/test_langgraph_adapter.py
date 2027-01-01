import asyncio
import pytest
from pathproof import AgentMonitor
from pathproof.langgraph_adapter import observe_node


def test_sync_node():
    with AgentMonitor("test").run("task") as run:
        wrapped = observe_node(run, "node", lambda state: {"value": state["value"] + 1})
        assert wrapped({"value": 1}) == {"value": 2}
        assert [e.event_type.value for e in run.run.events[-2:]] == ["external_step_started", "external_step_completed"]


def test_async_node():
    async def node(state):
        return state
    with AgentMonitor("test").run("task") as run:
        assert asyncio.run(observe_node(run, "node", node)({"value": 1})) == {"value": 1}


def test_failure_not_completed():
    def node(state):
        raise RuntimeError("failed")
    with AgentMonitor("test").run("task") as run:
        with pytest.raises(RuntimeError):
            observe_node(run, "node", node)({})
        assert run.run.events[-1].event_type.value == "external_step_started"
