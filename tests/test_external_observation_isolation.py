import asyncio

import pytest

from pathproof import AgentMonitor, EnforcementMode, Policy
from pathproof.exceptions import PolicyViolationError
from pathproof.integrations import observe_external_step
from pathproof.langgraph_adapter import observe_node


def test_observation_cannot_satisfy_a_tool_prerequisite():
    policy = Policy(required_steps_before_tools={"sensitive": {"verified"}},
                    enforcement_mode=EnforcementMode.BLOCK)
    calls = []
    with AgentMonitor("test", policy=policy).run("task") as run:
        observe_external_step(run, "langgraph", "verified")
        with pytest.raises(PolicyViolationError):
            run.tool_call(name="sensitive", arguments={}, function=lambda: calls.append(1))
    assert calls == []


def test_observed_node_does_not_apply_step_policy_after_its_side_effect():
    policy = Policy(max_steps=0, enforcement_mode=EnforcementMode.BLOCK)
    calls = []
    with AgentMonitor("test", policy=policy).run("task") as run:
        node = observe_node(run, "node", lambda state: calls.append(1) or {"ok": True})
        assert node({}) == {"ok": True}
    assert calls == [1]
    report = run.evaluate()
    assert not report.policy_violations
    assert report.metrics["steps"] == 0
    assert report.metrics["external_steps"] == 1


def test_internal_steps_still_satisfy_and_enforce_policy():
    policy = Policy(required_steps_before_tools={"sensitive": {"verified"}}, max_steps=1,
                    enforcement_mode=EnforcementMode.BLOCK)
    with AgentMonitor("test", policy=policy).run("task") as run:
        run.record_step("verified")
        assert run.tool_call(name="sensitive", arguments={}, function=lambda: 1) == 1
        run.record_output("done")
    assert run.evaluate().status == "passed"


def test_async_node_error_is_preserved_without_internal_step_policy():
    async def node(state):
        raise LookupError("node failed")

    policy = Policy(max_steps=0, enforcement_mode=EnforcementMode.BLOCK)
    with AgentMonitor("test", policy=policy).run("task") as run:
        with pytest.raises(LookupError, match="node failed"):
            asyncio.run(observe_node(run, "node", node)({}))
        assert run.run.events[-1].event_type.value == "external_step_started"
    assert not run.evaluate().policy_violations
