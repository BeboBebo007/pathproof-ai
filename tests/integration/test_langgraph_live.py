import asyncio
from typing import TypedDict
import pytest
from pathproof import AgentMonitor
from pathproof.langgraph_adapter import observe_node

langgraph = pytest.importorskip("langgraph.graph")
StateGraph, START, END = langgraph.StateGraph, langgraph.START, langgraph.END

class State(TypedDict):
    value: int

@pytest.mark.parametrize("asynchronous", [False, True])
def test_real_graph(asynchronous):
    def sync_node(state):
        return {"value": state["value"] + 1}
    async def async_node(state):
        return sync_node(state)
    with AgentMonitor("graph").run("test") as run:
        graph = StateGraph(State)
        graph.add_node("increment", observe_node(run, "increment", async_node if asynchronous else sync_node))
        graph.add_edge(START, "increment")
        graph.add_edge("increment", END)
        app = graph.compile()
        result = asyncio.run(app.ainvoke({"value": 1})) if asynchronous else app.invoke({"value": 1})
        assert result["value"] == 2
        assert [e.event_type.value for e in run.run.events[-2:]] == ["external_step_started", "external_step_completed"]
    assert run.evaluate().metrics["external_steps"] == 1
