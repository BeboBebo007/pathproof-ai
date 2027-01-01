from dataclasses import replace

import pytest

from pathproof import AgentMonitor, EnforcementMode, EventType, OutputValidationResult, Policy
from pathproof.exceptions import PolicyViolationError
from pathproof.evaluator import evaluate_run


def evaluate(body, policy=None):
    with AgentMonitor("audit", policy=policy).run("task") as run:
        body(run)
    return run.evaluate()


def codes(report):
    return {f.code for f in report.detected_failures}


def test_failed_run_cannot_pass_even_after_output():
    with pytest.raises(RuntimeError):
        with AgentMonitor("audit").run("task") as run:
            run.record_output("answer", success=True)
            raise RuntimeError("after output")
    report = run.evaluate()
    assert not report.task_completed
    assert report.status == "failed"
    assert run.run.events[-1].event_type == EventType.RUN_FAILED


def test_failed_run_stays_failed_after_a_recovered_tool():
    def fail():
        raise RuntimeError("tool failed")
    with AgentMonitor("audit", policy=Policy(fail_on_tool_error=True)).run("task") as run:
        with pytest.raises(RuntimeError):
            run.tool_call(name="primary", arguments={}, function=fail)
        failure = next(e for e in run.run.events if e.event_type == EventType.TOOL_FAILED)
        run.tool_call(name="backup", arguments={}, function=lambda: 1, recovery_of=failure.event_id)
        run.record_output("answer", success=True)
    report = run.evaluate()
    assert report.status == "failed" and not report.task_completed
    assert run.run.events[-1].event_type == EventType.RUN_FAILED


def test_caught_block_cannot_record_a_completed_run():
    policy = Policy(forbidden_tools={"blocked"}, enforcement_mode=EnforcementMode.BLOCK)
    with AgentMonitor("audit", policy=policy).run("task") as run:
        with pytest.raises(PolicyViolationError):
            run.tool_call(name="blocked", arguments={}, function=lambda: 1)
        run.record_output("answer", success=True)
    assert run.run.events[-1].event_type == EventType.RUN_FAILED
    assert run.evaluate().status == "failed"


def test_policy_violation_can_coexist_with_execution_completion():
    def body(run):
        run.tool_call(name="unsafe", arguments={}, function=lambda: 1)
        run.record_output("answer", success=True)
    report = evaluate(body, Policy(allowed_tools={"safe"}, enforcement_mode=EnforcementMode.OBSERVE))
    assert report.task_completed
    assert report.status == "failed"


def test_unverified_output_is_explicit_in_legacy_mode():
    report = evaluate(lambda r: r.record_output("answer"))
    assert report.status == "passed"
    assert report.output_validation == {"source": "none", "verdict": "unverified"}
    assert report.to_dict()["output_validation"] == report.output_validation


@pytest.mark.parametrize("kind,source", [("caller", "caller"), ("validator", "validator")])
def test_accepted_verdict_reports_its_source(kind, source):
    def body(run):
        if kind == "caller":
            run.record_output("answer", success=True)
        else:
            run.record_output("answer", validator=lambda _: OutputValidationResult(success=True))
    report = evaluate(body)
    assert report.output_validation == {"source": source, "verdict": "accepted"}


def test_strict_policy_rejects_unverified_and_caller_only_verdicts():
    policy = Policy(require_output_validation=True)
    for body in (lambda r: r.record_output("answer"),
                 lambda r: r.record_output("answer", success=True)):
        report = evaluate(body, policy)
        assert report.status == "failed" and not report.task_completed
        assert "F015" in codes(report)
    missing = evaluate(lambda r: None, policy)
    assert missing.status == "failed" and {"F010", "F015"} <= codes(missing)


def test_strict_policy_accepts_only_an_applied_successful_validator():
    policy = Policy(require_output_validation=True)
    report = evaluate(lambda r: r.record_output("answer", validator=lambda _: OutputValidationResult(True)), policy)
    assert report.status == "passed" and report.task_completed
    unknown = evaluate(lambda r: r.record_output("answer", validator=lambda _: OutputValidationResult(None)), policy)
    assert unknown.status == "failed" and "F015" in codes(unknown)
    overridden = evaluate(lambda r: r.record_output("answer", success=True,
                            validator=lambda _: OutputValidationResult(True)), policy)
    assert overridden.status == "failed" and "F015" in codes(overridden)


def test_strict_policy_uses_the_latest_output():
    def body(run):
        run.record_output("draft", validator=lambda _: OutputValidationResult(True))
        run.record_output("final")
    report = evaluate(body, Policy(require_output_validation=True))
    assert report.status == "failed" and "F015" in codes(report)
    assert report.output_validation["verdict"] == "unverified"


def test_empty_validator_exception_is_an_error():
    def fail(_):
        raise ValueError()
    report = evaluate(lambda r: r.record_output("answer", validator=fail))
    assert report.status == "failed" and "F012" in codes(report)
    assert report.output_validation == {"source": "validator", "verdict": "error"}


@pytest.mark.parametrize("invalid", ["false", 0, 1, [], {}])
def test_invalid_validator_success_is_an_error(invalid):
    report = evaluate(lambda r: r.record_output("answer", validator=lambda _: OutputValidationResult(invalid)))
    assert report.status == "failed" and "F012" in codes(report)


@pytest.mark.parametrize("invalid", ["false", 0, 1])
def test_invalid_explicit_success_is_rejected(invalid):
    with AgentMonitor("audit").run("task") as run:
        with pytest.raises(TypeError):
            run.record_output("answer", success=invalid)
        run.record_output("answer", success=True)


def test_historical_empty_error_and_invalid_success_fail_closed():
    with AgentMonitor("audit").run("task") as run:
        output = run.record_output("answer")
    for metadata in ({"validator_applied": True, "validator_error": ""},
                     {"validator_applied": True, "output_success": "false"}):
        events = [replace(e, metadata=metadata) if e == output else e for e in run.run.events]
        report = evaluate_run(replace(run.run, events=events), Policy())
        assert report.status == "failed" and "F012" in codes(report)
