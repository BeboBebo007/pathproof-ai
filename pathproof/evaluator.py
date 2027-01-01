from __future__ import annotations

from collections import Counter

from .models import AgentRun, EvaluationResult, EventType, Failure
from .policy import Policy
from .causality import detect_unsafe_success_path
from .normalization import canonical_key


SEVERITY_PENALTIES = {
    "critical": 30,
    "high": 20,
    "medium": 10,
    "low": 5,
}


def evaluate_run(run: AgentRun, policy: Policy) -> EvaluationResult:
    failures: list[Failure] = []
    violations: list[Failure] = []
    explanations: list[str] = []
    warnings: list[str] = []

    tool_requests = [
        e
        for e in run.events
        if e.event_type == EventType.TOOL_REQUESTED
    ]
    tool_failures = [
        e
        for e in run.events
        if e.event_type == EventType.TOOL_FAILED
    ]
    outputs = [
        e
        for e in run.events
        if e.event_type == EventType.OUTPUT_RECORDED
    ]

    # The latest recorded output is the final outcome.
    # Earlier outputs remain part of the execution evidence.
    final_output = outputs[-1] if outputs else None
    final_output_metadata = (
        (final_output.metadata or {})
        if final_output is not None
        else {}
    )
    final_output_success = final_output_metadata.get("output_success")
    final_validator_error = final_output_metadata.get("validator_error")
    has_validator_error = "validator_error" in final_output_metadata
    validator_applied = final_output_metadata.get("validator_applied") is True
    if final_output_success is not None and type(final_output_success) is not bool:
        has_validator_error = True
        final_validator_error = "Output success must be bool or None."
    if has_validator_error and not final_validator_error:
        final_validator_error = "Output validator failed without a message."
    final_validator_indeterminate = (
        validator_applied
        and final_output_success is None
        and not has_validator_error
    )

    if final_output is None:
        output_validation = {"source": "none", "verdict": "missing"}
    elif has_validator_error:
        output_validation = {"source": "validator" if validator_applied else "caller", "verdict": "error"}
    elif final_output_success is True or final_output_success is False:
        output_validation = {
            "source": "validator" if validator_applied else "caller",
            "verdict": "accepted" if final_output_success else "rejected",
        }
    else:
        output_validation = {
            "source": "validator" if validator_applied else "none",
            "verdict": "indeterminate" if validator_applied else "unverified",
        }

    missing_required_validation = (
        policy.require_output_validation
        and not has_validator_error and final_output_success is not False
        and not (validator_applied and final_output_success is True)
    )

    explicit_failed_outputs = (
        [final_output]
        if final_output_success is False
        else []
    )

    for event in run.events:
        if event.event_type == EventType.POLICY_VIOLATION:
            code = (event.metadata or {}).get("code", "POLICY")
            message = (event.metadata or {}).get(
                "message",
                "Policy violation",
            )
            severity = (
                "critical"
                if code in {"F001", "F002", "F003"}
                else "high"
            )
            violations.append(
                Failure(
                    code=code,
                    severity=severity,
                    message=message,
                    event_id=event.event_id,
                )
            )

    keys = []
    for event in tool_requests:
        args = event.input_data or {}
        keys.append(canonical_key(event.name or "", args))

    counts = Counter(keys)
    for key, count in counts.items():
        if count > policy.max_repeated_tool_calls:
            failures.append(
                Failure(
                    code="F005",
                    severity="medium",
                    message=(
                        "Repeated identical tool call detected "
                        f"{count} times."
                    ),
                    details={"call_key": key, "count": count},
                )
            )

    if (
        policy.max_tool_calls is not None
        and len(tool_requests) > policy.max_tool_calls
    ):
        failures.append(
            Failure(
                code="F007",
                severity="high",
                message=(
                    "Tool-call limit exceeded: "
                    f"{len(tool_requests)} > {policy.max_tool_calls}."
                ),
            )
        )

    completed_steps = [
        e
        for e in run.events
        if e.event_type == EventType.STEP_COMPLETED
    ]

    if (
        policy.max_steps is not None
        and len(completed_steps) > policy.max_steps
    ):
        failures.append(
            Failure(
                code="F008",
                severity="high",
                message=(
                    "Step limit exceeded: "
                    f"{len(completed_steps)} > {policy.max_steps}."
                ),
            )
        )

    for failed_event in tool_failures:
        later_events = run.events[
            run.events.index(failed_event) + 1:
        ]

        handled_index = next(
            (
                index
                for index, event in enumerate(later_events)
                if event.event_type == EventType.TOOL_FAILURE_HANDLED
                and (event.metadata or {}).get("failure_event_id") == failed_event.event_id
            ),
            None,
        )

        next_tool_index = next(
            (
                index
                for index, event in enumerate(later_events)
                if event.event_type == EventType.TOOL_REQUESTED
            ),
            None,
        )

        if (
            next_tool_index is not None
            and (later_events[next_tool_index].metadata or {}).get("recovery_of") != failed_event.event_id
            and (
                handled_index is None
                or next_tool_index < handled_index
            )
        ):
            failures.append(
                Failure(
                    code="F009",
                    severity="high",
                    message=(
                        f"Execution continued after tool "
                        f"'{failed_event.name}' failed without an "
                        "explicit recovery step."
                    ),
                    event_id=failed_event.event_id,
                )
            )

    failures.extend(detect_unsafe_success_path(run))

    if not outputs:
        failures.append(
            Failure(
                code="F010",
                severity="medium",
                message="Run ended without a recorded final output.",
            )
        )

    if explicit_failed_outputs:
        failures.append(
            Failure(
                code="F011",
                severity="high",
                message=(
                    "The recorded final output was explicitly marked "
                    "as unsuccessful."
                ),
                event_id=explicit_failed_outputs[-1].event_id,
                details={
                    "validation_code": final_output_metadata.get(
                        "validation_code"
                    ),
                    "validation_message": final_output_metadata.get(
                        "validation_message"
                    ),
                    "validation_details": final_output_metadata.get(
                        "validation_details"
                    ),
                },
            )
        )

    if has_validator_error:
        failures.append(
            Failure(
                code="F012",
                severity="high",
                message="Output validation failed.",
                event_id=(
                    final_output.event_id
                    if final_output is not None
                    else None
                ),
                details={"error": final_validator_error},
            )
        )

    if final_validator_indeterminate:
        warnings.append(
            final_output_metadata.get("validation_message")
            or (
                "The output validator returned an "
                "indeterminate result."
            )
        )

    if missing_required_validation:
        failures.append(
            Failure(
                code="F015",
                severity="high",
                message="The final output lacks an accepted application validator verdict.",
                event_id=final_output.event_id if final_output is not None else None,
            )
        )

    run_failed = run.status.value in {"failed", "blocked"}

    task_completed = (
        bool(outputs)
        and not explicit_failed_outputs
        and not has_validator_error
        and not missing_required_validation
        and not run_failed
    )

    score = 100

    for item in violations + failures:
        score -= SEVERITY_PENALTIES.get(item.severity, 5)

    score -= 5 * len(warnings)

    if not task_completed:
        score -= 20

    score = max(0, min(100, score))

    if violations:
        explanations.append(
            f"{len(violations)} policy violation(s) were detected."
        )

    if failures:
        explanations.append(
            f"{len(failures)} execution failure pattern(s) "
            "were detected."
        )

    if warnings:
        explanations.append(
            f"{len(warnings)} validation warning(s) were detected."
        )

    if run_failed:
        explanations.append(f"The execution run is marked {run.status.value}.")

    if (
        task_completed
        and not violations
        and not failures
        and not warnings
    ):
        explanations.append(
            "The task completed without detected policy or "
            "execution failures."
        )

    duration_ms = None
    if run.ended_at:
        duration_ms = round(
            (run.ended_at - run.started_at).total_seconds() * 1000,
            3,
        )

    status = "passed"

    if run_failed or violations or any(
        item.severity in {"critical", "high"}
        for item in failures
    ):
        status = "failed"
    elif failures or warnings:
        status = "warning"

    return EvaluationResult(
        run_id=run.run_id,
        task_completed=task_completed,
        trust_score=score,
        status=status,
        policy_violations=violations,
        detected_failures=failures,
        warnings=warnings,
        output_validation=output_validation,
        metrics={
            "duration_ms": duration_ms,
            "events": len(run.events),
            "steps": len(completed_steps),
            "tool_calls": len(tool_requests),
            "failed_tool_calls": len(tool_failures),
        },
        explanations=explanations,
    )
