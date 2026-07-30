from __future__ import annotations

from pathproof import AgentMonitor, EnforcementMode, Policy
from pathproof.exceptions import PolicyViolationError


def policy_codes(report) -> list[str]:
    return [item.code for item in report.policy_violations]


def run_observe_scenario():
    executed: list[str] = []

    policy = Policy(
        allowed_tools={"safe_tool"},
        enforcement_mode=EnforcementMode.OBSERVE,
    )
    monitor = AgentMonitor("observe-agent", policy=policy)

    with monitor.run("Observe a disallowed tool call") as run:
        result = run.tool_call(
            name="dangerous_tool",
            arguments={"action": "delete"},
            function=lambda action: (
                executed.append(action)
                or {"ok": True, "action": action}
            ),
        )
        run.record_output(result, success=True)

    report = run.evaluate()

    assert executed == ["delete"]
    assert "F001" in policy_codes(report)

    print("OBSERVE")
    print("Tool executed:", bool(executed))
    print("Status:", report.status)
    print("Trust score:", report.trust_score)
    print("Policy codes:", policy_codes(report))

    return report


def run_block_scenario():
    executed: list[str] = []

    policy = Policy(
        allowed_tools={"safe_tool"},
        enforcement_mode=EnforcementMode.BLOCK,
    )
    monitor = AgentMonitor("block-agent", policy=policy)

    try:
        with monitor.run("Block a disallowed tool call") as run:
            run.tool_call(
                name="dangerous_tool",
                arguments={"action": "delete"},
                function=lambda action: (
                    executed.append(action)
                    or {"ok": True, "action": action}
                ),
            )
    except PolicyViolationError as exc:
        blocked_message = str(exc)
    else:
        raise AssertionError("BLOCK mode did not stop the violation.")

    report = run.evaluate()

    assert executed == []
    assert run.run.status.value == "blocked"
    assert "F001" in policy_codes(report)

    print()
    print("BLOCK")
    print("Tool executed:", bool(executed))
    print("Run state:", run.run.status.value)
    print("Status:", report.status)
    print("Trust score:", report.trust_score)
    print("Policy codes:", policy_codes(report))
    print("Exception:", blocked_message)

    return report


def main() -> None:
    print("PathProof Policy Enforcement Modes")
    print("=" * 40)

    run_observe_scenario()
    run_block_scenario()

    print()
    print("POLICY ENFORCEMENT MODES DEMONSTRATOR: PASSED")


if __name__ == "__main__":
    main()
