"""Cross-feature regression tests for rehabilitation tasks 006–009."""
import pytest

from pathproof import (
    AgentMonitor, EnforcementMode, EventType, OutputValidationResult,
    Policy, build_causal_graph,
)
from pathproof.exceptions import ApprovalRequiredError, PolicyViolationError


@pytest.mark.parametrize("mode", [EnforcementMode.BLOCK, EnforcementMode.REQUIRE_APPROVAL])
def test_revoked_approval_cannot_be_overridden_by_validated_output(mode):
    policy = Policy(approval_required_tools={"write"}, enforcement_mode=mode,
                    require_output_validation=True)
    calls = []
    with AgentMonitor("regression", policy=policy).run("task") as run:
        run.approve("write")
        run.deny("write")
        expected_error = (ApprovalRequiredError if mode == EnforcementMode.REQUIRE_APPROVAL
                          else PolicyViolationError)
        with pytest.raises(expected_error):
            run.tool_call(name="write", arguments={}, function=lambda: calls.append(1))
        run.record_output("answer", validator=lambda _: OutputValidationResult(True))
    report = run.evaluate()
    assert not calls
    assert report.status == "failed"
    assert report.output_validation["verdict"] == "accepted"


@pytest.mark.parametrize("linked", [False, True])
def test_validator_does_not_replace_explicit_recovery(linked):
    policy = Policy(require_output_validation=True)
    with AgentMonitor("regression", policy=policy).run("task") as run:
        run.tool_call(name="primary", arguments={}, function=lambda: 1 / 0)
        failure = next(e for e in run.run.events if e.event_type == EventType.TOOL_FAILED)
        run.handle_tool_failure("primary")
        kwargs = {"recovery_of": failure.event_id} if linked else {}
        run.tool_call(name="backup", arguments={}, function=lambda: 1, **kwargs)
        result = next(e for e in run.run.events if e.event_type == EventType.TOOL_SUCCEEDED)
        output = run.record_output("answer", evidence_event_ids=[result.event_id],
                                   validator=lambda _: OutputValidationResult(True))
    report = run.evaluate()
    assert ("F014" in {f.code for f in report.detected_failures}) is not linked
    assert report.status == ("passed" if linked else "failed")
    assert any(l.source_event_id == result.event_id and l.target_event_id == output.event_id
               and l.relation == "supports_output" for l in build_causal_graph(run.run).links)


def test_explicit_evidence_does_not_replace_output_validation():
    with AgentMonitor("regression", policy=Policy(require_output_validation=True)).run("task") as run:
        step = run.record_step("check")
        run.record_output("answer", evidence_event_ids=[step.event_id], success=True)
    report = run.evaluate()
    assert report.status == "failed"
    assert "F015" in {f.code for f in report.detected_failures}


@pytest.mark.parametrize("linked", [False, True])
@pytest.mark.parametrize("noise_count", [0, 1, 10, 100])
def test_recovery_verdict_independent_of_unrelated_successes(linked, noise_count):
    with AgentMonitor("recovery", policy=Policy(require_output_validation=True)).run("task") as run:
        run.tool_call(name="primary", arguments={}, function=lambda: 1 / 0)
        failure = next(e for e in run.run.events if e.event_type == EventType.TOOL_FAILED)
        run.handle_tool_failure("primary")
        for i in range(noise_count):
            run.tool_call(name="unrelated", arguments={"i": i}, function=lambda i: i)
        kwargs = {"recovery_of": failure.event_id} if linked else {}
        run.tool_call(name="backup", arguments={}, function=lambda: 1, **kwargs)
        run.record_output("answer", validator=lambda _: OutputValidationResult(True))
    report = run.evaluate()
    assert ("F014" in {f.code for f in report.detected_failures}) is not linked


@pytest.mark.parametrize("linked", [False, True])
@pytest.mark.parametrize("valid", [False, True])
@pytest.mark.parametrize("noise_count", [0, 3, 30])
def test_joint_recovery_and_validation_oracle(linked, valid, noise_count):
    """Independent fixture oracle: both explicit recovery and valid output required."""
    with AgentMonitor("oracle", policy=Policy(require_output_validation=True)).run("task") as run:
        run.tool_call(name="primary", arguments={}, function=lambda: 1 / 0)
        failure = next(e for e in run.run.events if e.event_type == EventType.TOOL_FAILED)
        run.handle_tool_failure("primary")
        for i in range(noise_count):
            run.tool_call(name="noise", arguments={"i": i}, function=lambda i: i)
        run.tool_call(name="backup", arguments={}, function=lambda: 1,
                      **({"recovery_of": failure.event_id} if linked else {}))
        run.record_output("answer", validator=lambda _: OutputValidationResult(valid))
    report = run.evaluate()
    assert (report.status == "passed") == (linked and valid)


@pytest.mark.parametrize("linked", [False, True])
@pytest.mark.parametrize("valid", [False, True])
def test_evidence_value_over_output_only_reference(linked, valid):
    """Ablation against an explicitly limited output-only decision, not a competitor."""
    with AgentMonitor("ablation", policy=Policy(require_output_validation=True)).run("task") as run:
        run.tool_call(name="primary", arguments={}, function=lambda: 1 / 0)
        failure = next(e for e in run.run.events if e.event_type == EventType.TOOL_FAILED)
        run.handle_tool_failure("primary")
        run.tool_call(name="backup", arguments={}, function=lambda: 1,
                      **({"recovery_of": failure.event_id} if linked else {}))
        run.record_output("answer", validator=lambda _: OutputValidationResult(valid))
    expected = linked and valid
    output_only = valid
    pathproof = run.evaluate().status == "passed"
    assert pathproof == expected
    assert (output_only != expected) == (valid and not linked)


@pytest.mark.parametrize("linked", [False, True])
@pytest.mark.parametrize("valid", [False, True])
@pytest.mark.parametrize("noise_count", [0, 3, 30])
def test_recovery_aware_reference_parity(linked, valid, noise_count):
    """Compare with a custom recovery-aware state machine, not a vendor product."""
    pending = {"primary"}
    with AgentMonitor("parity", policy=Policy(require_output_validation=True)).run("task") as run:
        run.tool_call(name="primary", arguments={}, function=lambda: 1 / 0)
        failure = next(e for e in run.run.events if e.event_type == EventType.TOOL_FAILED)
        run.handle_tool_failure("primary")
        for i in range(noise_count):
            run.tool_call(name="noise", arguments={"i": i}, function=lambda i: i)
        run.tool_call(name="backup", arguments={}, function=lambda: 1,
                      **({"recovery_of": failure.event_id} if linked else {}))
        if linked:
            pending.remove("primary")
        run.record_output("answer", validator=lambda _: OutputValidationResult(valid))
    reference = valid and not pending
    assert (run.evaluate().status == "passed") == reference
