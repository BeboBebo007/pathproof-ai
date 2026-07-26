import pytest

from pathproof import AgentMonitor, Policy, EnforcementMode
from pathproof.exceptions import PolicyViolationError


def test_successful_run():
    monitor = AgentMonitor("demo_agent")
    with monitor.run("demo task") as run:
        result = run.tool_call(
            name="echo",
            arguments={"value": 7},
            function=lambda value: {"value": value},
        )
        run.record_output(result)

    report = run.evaluate()
    assert report.task_completed is True
    assert report.trust_score == 100
    assert report.status == "passed"


def test_repeated_tool_call_detection():
    policy = Policy(max_repeated_tool_calls=2)
    monitor = AgentMonitor("demo_agent", policy=policy)

    with monitor.run("repeat task") as run:
        for _ in range(3):
            run.tool_call(
                name="echo",
                arguments={"value": 7},
                function=lambda value: {"value": value},
            )
        run.record_output({"ok": True})

    report = run.evaluate()
    assert any(f.code == "F005" for f in report.detected_failures)
    assert report.status == "warning"


def test_blocked_tool():
    policy = Policy(
        allowed_tools={"safe_tool"},
        enforcement_mode=EnforcementMode.BLOCK,
    )
    monitor = AgentMonitor("demo_agent", policy=policy)

    with pytest.raises(PolicyViolationError):
        with monitor.run("blocked task") as run:
            run.tool_call(
                name="dangerous_tool",
                arguments={},
                function=lambda: {"ok": True},
            )


def test_missing_output():
    monitor = AgentMonitor("demo_agent")
    with monitor.run("no output") as run:
        run.record_step("done")

    report = run.evaluate()
    assert any(f.code == "F010" for f in report.detected_failures)
    assert report.task_completed is False

from pathproof.exceptions import ApprovalRequiredError
from pathproof.observe import observe


def test_approval_missing_is_reported_in_observe_mode():
    policy = Policy(
        approval_required_tools={"refund"},
        enforcement_mode=EnforcementMode.OBSERVE,
    )
    monitor = AgentMonitor("demo_agent", policy=policy)

    with monitor.run("approval task") as run:
        run.tool_call(name="refund", arguments={}, function=lambda: {"ok": True})
        run.record_output({"ok": True})

    report = run.evaluate()
    assert any(v.code == "F003" for v in report.policy_violations)


def test_require_approval_mode_stops_until_approved():
    policy = Policy(
        approval_required_tools={"refund"},
        enforcement_mode=EnforcementMode.REQUIRE_APPROVAL,
    )
    monitor = AgentMonitor("demo_agent", policy=policy)

    with pytest.raises(ApprovalRequiredError):
        with monitor.run("approval task") as run:
            run.tool_call(name="refund", arguments={}, function=lambda: {"ok": True})


def test_blocked_run_remains_blocked():
    policy = Policy(forbidden_tools={"danger"}, enforcement_mode=EnforcementMode.BLOCK)
    monitor = AgentMonitor("demo_agent", policy=policy)

    with pytest.raises(PolicyViolationError):
        with monitor.run("blocked") as run:
            run.tool_call(name="danger", arguments={}, function=lambda: None)

    assert run.run.status.value == "blocked"


def test_max_steps_counts_declared_steps_not_all_events():
    policy = Policy(max_steps=1)
    monitor = AgentMonitor("demo_agent", policy=policy)

    with monitor.run("step task") as run:
        run.record_step("one")
        run.tool_call(name="echo", arguments={"x": 1}, function=lambda x: x)
        run.record_output({"ok": True})

    report = run.evaluate()
    assert not any(f.code == "F008" for f in report.detected_failures)


def test_nested_arguments_are_canonicalized_for_repeat_detection():
    policy = Policy(max_repeated_tool_calls=1)
    monitor = AgentMonitor("demo_agent", policy=policy)

    with monitor.run("nested") as run:
        for _ in range(2):
            run.tool_call(
                name="search",
                arguments={"filters": {"status": ["open", "new"]}},
                function=lambda filters: filters,
            )
        run.record_output({"ok": True})

    report = run.evaluate()
    assert any(f.code == "F005" for f in report.detected_failures)


def test_observe_evaluates_after_run_is_closed():
    @observe(agent_name="decorated")
    def agent():
        return {"ok": True}

    agent()
    assert agent.last_run.run.ended_at is not None
    assert agent.last_report.metrics["duration_ms"] is not None


from pathproof.exceptions import RuntimeLimitError

def test_tool_limit_is_enforced_before_extra_call():
    policy = Policy(max_tool_calls=1, enforcement_mode=EnforcementMode.WARN)
    monitor = AgentMonitor("limited", policy=policy)
    with pytest.raises(RuntimeLimitError):
        with monitor.run("limit") as run:
            run.tool_call(name="one", arguments={}, function=lambda: 1)
            run.tool_call(name="two", arguments={}, function=lambda: 2)


def test_step_limit_is_enforced_during_run():
    policy = Policy(max_steps=1, enforcement_mode=EnforcementMode.WARN)
    monitor = AgentMonitor("limited", policy=policy)
    with pytest.raises(RuntimeLimitError):
        with monitor.run("limit") as run:
            run.record_step("one")
            run.record_step("two")


def test_unhandled_tool_failure_then_next_tool_is_f009():
    monitor = AgentMonitor("demo")
    with monitor.run("failure") as run:
        run.tool_call(name="broken", arguments={}, function=lambda: (_ for _ in ()).throw(ValueError("boom")))
        run.tool_call(name="next", arguments={}, function=lambda: {"ok": True})
        run.record_output({"ok": True})
    report = run.evaluate()
    assert any(f.code == "F009" for f in report.detected_failures)


def test_handled_tool_failure_does_not_raise_f009():
    monitor = AgentMonitor("demo")
    with monitor.run("recovery") as run:
        run.tool_call(name="broken", arguments={}, function=lambda: (_ for _ in ()).throw(ValueError("boom")))
        run.handle_tool_failure("broken", note="Fallback selected")
        run.tool_call(name="fallback", arguments={}, function=lambda: {"ok": True})
        run.record_output({"ok": True})
    report = run.evaluate()
    assert not any(f.code == "F009" for f in report.detected_failures)


def test_tool_decorator_records_call():
    monitor = AgentMonitor("demo")
    with monitor.run("wrapped tool") as run:
        @run.tool()
        def echo(value):
            return {"value": value}
        result = echo(value=9)
        run.record_output(result)
    report = run.evaluate()
    assert report.metrics["tool_calls"] == 1
    assert report.task_completed is True


def test_tool_decorator_rejects_positional_args():
    monitor = AgentMonitor("demo")
    with monitor.run("wrapped tool") as run:
        @run.tool()
        def echo(value):
            return value
        with pytest.raises(TypeError):
            echo(9)
        run.record_output({"ok": True})


from pathproof import (
    build_evidence_bundle,
    verify_evidence_bundle,
    compare_runs,
    create_regression_case,
    check_regression,
)


def test_evidence_bundle_verifies_and_detects_tampering():
    monitor = AgentMonitor("evidence")
    with monitor.run("evidence task") as run:
        run.record_output({"ok": True})
    report = run.evaluate()
    bundle = build_evidence_bundle(run.run, report)
    assert bundle.verify() is True
    tampered = bundle.to_dict()
    tampered["run"]["task"] = "changed"
    assert verify_evidence_bundle(tampered) is False


def test_evidence_fingerprint_is_stable_for_same_payload():
    monitor = AgentMonitor("evidence")
    with monitor.run("stable") as run:
        run.record_output({"ok": True})
    report = run.evaluate()
    first = build_evidence_bundle(run.run, report)
    second = build_evidence_bundle(run.run, report)
    assert first.run_fingerprint == second.run_fingerprint
    assert first.bundle_fingerprint == second.bundle_fingerprint


def test_compare_runs_detects_new_tool_and_sequence_change():
    monitor = AgentMonitor("compare")
    with monitor.run("base") as base:
        base.tool_call(name="search", arguments={}, function=lambda: 1)
        base.record_output({"ok": True})
    with monitor.run("candidate") as candidate:
        candidate.tool_call(name="search", arguments={}, function=lambda: 1)
        candidate.tool_call(name="delete", arguments={}, function=lambda: 1)
        candidate.record_output({"ok": True})
    comparison = compare_runs(base.run.to_dict(), candidate.run.to_dict())
    assert comparison["regression_detected"] is True
    assert "delete" in comparison["summary"]["new_tools"]


def test_compare_runs_uses_evaluations_for_new_failure_codes():
    clean = AgentMonitor("clean")
    with clean.run("base") as base:
        base.record_output({"ok": True})
    repeated = AgentMonitor("repeat", policy=Policy(max_repeated_tool_calls=1))
    with repeated.run("candidate") as candidate:
        for _ in range(2):
            candidate.tool_call(name="echo", arguments={"x": 1}, function=lambda x: x)
        candidate.record_output({"ok": True})
    base_eval = base.evaluate()
    cand_eval = candidate.evaluate()
    comparison = compare_runs(
        base.run.to_dict(), candidate.run.to_dict(),
        baseline_evaluation=base_eval.to_dict(),
        candidate_evaluation=cand_eval.to_dict(),
    )
    assert "F005" in comparison["summary"]["new_failures"]


def test_regression_case_can_be_saved_loaded_and_checked(tmp_path):
    monitor = AgentMonitor("source", policy=Policy(max_repeated_tool_calls=1))
    with monitor.run("source") as source:
        for _ in range(2):
            source.tool_call(name="echo", arguments={"x": 1}, function=lambda x: x)
        source.record_output({"ok": True})
    source_report = source.evaluate()
    case = create_regression_case(source_report, name="No repeated echo", minimum_trust_score=80)
    path = case.save(tmp_path / "case.json")
    loaded = type(case).load(path)

    fixed = AgentMonitor("fixed")
    with fixed.run("fixed") as candidate:
        candidate.tool_call(name="echo", arguments={"x": 1}, function=lambda x: x)
        candidate.record_output({"ok": True})
    result = check_regression(loaded, candidate.evaluate())
    assert result.passed is True


def test_regression_case_fails_when_original_failure_remains():
    monitor = AgentMonitor("source", policy=Policy(max_repeated_tool_calls=1))
    with monitor.run("source") as source:
        for _ in range(2):
            source.tool_call(name="echo", arguments={"x": 1}, function=lambda x: x)
        source.record_output({"ok": True})
    source_report = source.evaluate()
    case = create_regression_case(source_report, name="No repeats", minimum_trust_score=0)
    result = check_regression(case, source_report)
    assert result.passed is False
    assert any("F005" in reason for reason in result.reasons)

def test_false_output_is_currently_treated_as_completed():
    monitor = AgentMonitor("false-output-test")

    with monitor.run("Record a negative-looking output") as run:
        run.record_output({"ok": False})

    report = run.evaluate()

    assert report.task_completed is True
    assert report.status == "passed"
    assert report.trust_score == 100
    assert run.run.events[-2].output_data == {"ok": False}

def test_explicit_unsuccessful_output_fails_evaluation():
    monitor = AgentMonitor("explicit-failure-test")

    with monitor.run("Record an explicitly unsuccessful output") as run:
        run.record_output({"ok": False}, success=False)

    report = run.evaluate()

    assert report.task_completed is False
    assert report.status == "failed"
    assert report.trust_score == 60
    assert any(
        failure.code == "F011"
        for failure in report.detected_failures
    )
    assert any(
        "explicitly marked as unsuccessful" in explanation
        or "execution failure pattern" in explanation
        for explanation in report.explanations
    )

