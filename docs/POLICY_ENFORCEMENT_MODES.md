# Policy Enforcement Modes

## Purpose

PathProof separates **detecting a policy violation** from **preventing an
action**. Applications must choose the enforcement behavior that matches their
risk model.

The default is:

```python
Policy(enforcement_mode=EnforcementMode.OBSERVE)
```

In `OBSERVE` mode, PathProof records violations and includes them in the
evaluation report, but the monitored tool call continues.

This default supports safe adoption in existing systems: teams can first observe
what would violate a policy without unexpectedly stopping a live workflow.

## Public API

Use the exact parameter and enum names:

```python
from pathproof import EnforcementMode, Policy

policy = Policy(
    enforcement_mode=EnforcementMode.BLOCK,
)
```

Correct:

- `enforcement_mode=...`
- `EnforcementMode.BLOCK`

Incorrect:

- `mode=...`
- `EnforcementMode.BLOCKING`

## Mode behavior

### `EnforcementMode.OBSERVE`

This is the default.

- policy violations are recorded;
- evaluation and trust scoring include those violations;
- tool execution continues;
- runtime-limit violations are recorded and execution continues.

Use this mode for evaluation, migration, testing, and non-disruptive monitoring.

### `EnforcementMode.WARN`

- ordinary tool-policy violations are recorded;
- runtime-limit breaches raise `RuntimeLimitError`.

Use this mode only when that mixed behavior is intentional.

### `EnforcementMode.REQUIRE_APPROVAL`

- approval-required tools must be approved with `run.approve(tool_name)`;
- a missing approval raises `ApprovalRequiredError`;
- runtime-limit breaches raise `RuntimeLimitError`;
- other policy violations are recorded unless another rule stops execution.

Use this mode for workflows where human or external approval is the primary
gate.

### `EnforcementMode.BLOCK`

- the first declared policy violation raises `PolicyViolationError`;
- the guarded action is not executed;
- the run remains marked as blocked.

Use this mode when a declared violation must prevent execution.

## Observe example

```python
from pathproof import AgentMonitor, Policy

executed = []

policy = Policy(allowed_tools={"safe_tool"})
monitor = AgentMonitor("observe-agent", policy=policy)

with monitor.run("Observe a disallowed tool") as run:
    result = run.tool_call(
        name="dangerous_tool",
        arguments={},
        function=lambda: executed.append(True) or {"ok": True},
    )
    run.record_output(result, success=True)

report = run.evaluate()

assert executed == [True]
assert any(item.code == "F001" for item in report.policy_violations)
```

The violation is visible, but the function ran.

## Block example

```python
from pathproof import AgentMonitor, EnforcementMode, Policy
from pathproof.exceptions import PolicyViolationError

executed = []

policy = Policy(
    allowed_tools={"safe_tool"},
    enforcement_mode=EnforcementMode.BLOCK,
)
monitor = AgentMonitor("block-agent", policy=policy)

try:
    with monitor.run("Block a disallowed tool") as run:
        run.tool_call(
            name="dangerous_tool",
            arguments={},
            function=lambda: executed.append(True) or {"ok": True},
        )
except PolicyViolationError:
    pass

assert executed == []
assert run.run.status.value == "blocked"
```

The violation is recorded and the function does not run.

## Scope

`BLOCK` prevents actions only when they pass through PathProof's monitored
interfaces and violate a declared rule. It does not automatically detect every
real-world risk, factual error, hidden side effect, or unmonitored action.

PathProof should remain one assurance layer within a broader control system.
