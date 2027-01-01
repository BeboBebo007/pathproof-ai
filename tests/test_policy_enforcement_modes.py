from __future__ import annotations

import pytest

from pathproof import AgentMonitor, EnforcementMode, Policy
from pathproof.exceptions import PolicyViolationError


def test_policy_defaults_to_observe() -> None:
    policy = Policy()

    assert policy.enforcement_mode is EnforcementMode.OBSERVE


def test_observe_records_violation_and_allows_tool_execution() -> None:
    executed: list[str] = []

    policy = Policy(allowed_tools={"safe_tool"})
    monitor = AgentMonitor("observe-agent", policy=policy)

    with monitor.run("Observe a disallowed tool") as run:
        result = run.tool_call(
            name="dangerous_tool",
            arguments={"action": "delete"},
            function=lambda action: (
                executed.append(action)
                or {"ok": True}
            ),
        )
        run.record_output(result, success=True)

    report = run.evaluate()
    codes = {item.code for item in report.policy_violations}

    assert executed == ["delete"]
    assert "F001" in codes


def test_block_records_violation_and_prevents_tool_execution() -> None:
    executed: list[str] = []

    policy = Policy(
        allowed_tools={"safe_tool"},
        enforcement_mode=EnforcementMode.BLOCK,
    )
    monitor = AgentMonitor("block-agent", policy=policy)

    with pytest.raises(PolicyViolationError):
        with monitor.run("Block a disallowed tool") as run:
            run.tool_call(
                name="dangerous_tool",
                arguments={"action": "delete"},
                function=lambda action: (
                    executed.append(action)
                    or {"ok": True}
                ),
            )

    report = run.evaluate()
    codes = {item.code for item in report.policy_violations}

    assert executed == []
    assert run.run.status.value == "blocked"
    assert report.task_completed is False
    assert "F001" in codes


def test_public_enforcement_names_are_exact() -> None:
    assert EnforcementMode.BLOCK.value == "block"
    assert not hasattr(EnforcementMode, "BLOCKING")

import pytest
from pathproof.exceptions import PolicyViolationError, ApprovalRequiredError


@pytest.mark.parametrize("mode,error", [
    (EnforcementMode.BLOCK, PolicyViolationError),
    (EnforcementMode.REQUIRE_APPROVAL, ApprovalRequiredError),
])
def test_denial_revokes_previous_approval(mode, error):
    from pathproof import AgentMonitor, Policy
    monitor = AgentMonitor("approval-test", policy=Policy(
        approval_required_tools={"a", "b"}, enforcement_mode=mode))
    run = monitor.run("approval lifecycle")
    calls = []
    run.approve("a")
    run.approve("b")
    run.deny("a")
    with pytest.raises(error):
        run.tool_call(name="a", arguments={}, function=lambda: calls.append("a"))
    assert calls == []
    run.tool_call(name="b", arguments={}, function=lambda: calls.append("b"))
    run.approve("a")
    run.tool_call(name="a", arguments={}, function=lambda: calls.append("a"))
    assert calls == ["b", "a"]
    run.close()
