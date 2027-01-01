import pytest
from pathproof import AgentMonitor, Policy, EnforcementMode
from pathproof.exceptions import PolicyViolationError


def test_incremental_limits():
    policy = Policy(max_tool_calls=2, max_steps=2, enforcement_mode=EnforcementMode.BLOCK)
    with AgentMonitor("test", policy=policy).run("task") as run:
        for i in range(2):
            run.record_step(str(i))
            run.tool_call(name="read", arguments={}, function=lambda: 1)
        with pytest.raises(PolicyViolationError):
            run.tool_call(name="read", arguments={}, function=lambda: 1)
        with pytest.raises(PolicyViolationError):
            run.record_step("third")
    assert run._tool_count == 2
    assert run._step_count == 2
