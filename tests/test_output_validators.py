from pathproof import AgentMonitor, OutputValidationResult


def test_validator_success_passes_evaluation():
    monitor = AgentMonitor("validator-success")

    def validator(output):
        return OutputValidationResult(
            success=output["ok"] is True,
            code="OUTPUT_OK",
            message="The output satisfies the required conditions.",
        )

    with monitor.run("Validate a successful output") as run:
        run.record_output({"ok": True}, validator=validator)

    report = run.evaluate()
    output_event = run.run.events[-2]

    assert report.task_completed is True
    assert report.status == "passed"
    assert report.trust_score == 100
    assert report.detected_failures == []
    assert output_event.metadata["output_success"] is True
    assert output_event.metadata["validation_code"] == "OUTPUT_OK"


def test_validator_failure_creates_f011():
    monitor = AgentMonitor("validator-failure")

    def validator(output):
        return OutputValidationResult(
            success=False,
            code="OUTPUT_INVALID",
            message=(
                "The output does not satisfy the required conditions."
            ),
            details={"received": output},
        )

    with monitor.run("Validate an unsuccessful output") as run:
        run.record_output({"ok": False}, validator=validator)

    report = run.evaluate()

    assert report.task_completed is False
    assert report.status == "failed"
    assert report.trust_score == 60
    assert any(
        failure.code == "F011"
        for failure in report.detected_failures
    )


def test_validator_indeterminate_creates_warning():
    monitor = AgentMonitor("validator-indeterminate")

    def validator(output):
        return OutputValidationResult(
            success=None,
            code="OUTPUT_UNKNOWN",
            message=(
                "The validator could not determine the outcome."
            ),
        )

    with monitor.run("Validate an uncertain output") as run:
        run.record_output(
            {"value": "unknown"},
            validator=validator,
        )

    report = run.evaluate()

    assert report.task_completed is True
    assert report.status == "warning"
    assert report.trust_score == 95
    assert report.warnings == [
        "The validator could not determine the outcome."
    ]
    assert not any(
        failure.code in {"F011", "F012"}
        for failure in report.detected_failures
    )


def test_validator_exception_creates_f012_without_crashing_run():
    monitor = AgentMonitor("validator-error")

    def validator(output):
        raise ValueError("validator boom")

    with monitor.run("Validate with a broken validator") as run:
        run.record_output({"ok": True}, validator=validator)

    report = run.evaluate()
    failure = next(
        item
        for item in report.detected_failures
        if item.code == "F012"
    )

    assert report.task_completed is False
    assert report.status == "failed"
    assert report.trust_score == 60
    assert failure.details["error"] == "validator boom"


def test_explicit_success_true_overrides_validator():
    monitor = AgentMonitor("explicit-success-priority")
    validator_calls = []

    def validator(output):
        validator_calls.append(output)
        raise AssertionError("Validator must not run.")

    with monitor.run("Prefer explicit success") as run:
        run.record_output(
            {"ok": True},
            success=True,
            validator=validator,
        )

    report = run.evaluate()

    assert validator_calls == []
    assert report.status == "passed"
    assert report.trust_score == 100


def test_explicit_success_false_overrides_validator():
    monitor = AgentMonitor("explicit-failure-priority")
    validator_calls = []

    def validator(output):
        validator_calls.append(output)
        return OutputValidationResult(success=True)

    with monitor.run("Prefer explicit failure") as run:
        run.record_output(
            {"ok": False},
            success=False,
            validator=validator,
        )

    report = run.evaluate()

    assert validator_calls == []
    assert report.status == "failed"
    assert report.trust_score == 60
    assert any(
        failure.code == "F011"
        for failure in report.detected_failures
    )


def test_no_validator_preserves_backward_compatibility():
    monitor = AgentMonitor("validator-backward-compatibility")

    with monitor.run("Record without a semantic verdict") as run:
        run.record_output({"ok": False})

    report = run.evaluate()

    assert report.task_completed is True
    assert report.status == "passed"
    assert report.trust_score == 100


def test_latest_validated_output_is_authoritative():
    monitor = AgentMonitor("validator-final-output")

    def failed_validator(output):
        return OutputValidationResult(success=False)

    def passed_validator(output):
        return OutputValidationResult(success=True)

    with monitor.run("Recover with a final valid output") as run:
        run.record_output(
            {"stage": "draft"},
            validator=failed_validator,
        )
        run.record_output(
            {"stage": "final"},
            validator=passed_validator,
        )

    report = run.evaluate()

    assert report.task_completed is True
    assert report.status == "passed"
    assert report.trust_score == 100
    assert not any(
        failure.code == "F011"
        for failure in report.detected_failures
    )


def test_validator_explanation_and_details_are_preserved():
    monitor = AgentMonitor("validator-metadata")

    def validator(output):
        return OutputValidationResult(
            success=False,
            code="MISSING_FIELD",
            message="A required field is missing.",
            details={"field": "answer"},
        )

    with monitor.run("Preserve validator evidence") as run:
        run.record_output({"ok": False}, validator=validator)

    output_event = run.run.events[-2]
    report = run.evaluate()
    failure = next(
        item
        for item in report.detected_failures
        if item.code == "F011"
    )

    assert output_event.metadata["validation_code"] == (
        "MISSING_FIELD"
    )
    assert output_event.metadata["validation_message"] == (
        "A required field is missing."
    )
    assert output_event.metadata["validation_details"] == {
        "field": "answer"
    }
    assert failure.details["validation_code"] == "MISSING_FIELD"
    assert failure.details["validation_details"] == {
        "field": "answer"
    }


def test_invalid_validator_return_type_creates_f012():
    monitor = AgentMonitor("validator-invalid-return")

    def validator(output):
        return False

    with monitor.run("Reject an invalid validator return") as run:
        run.record_output({"ok": False}, validator=validator)

    report = run.evaluate()
    failure = next(
        item
        for item in report.detected_failures
        if item.code == "F012"
    )

    assert report.task_completed is False
    assert report.status == "failed"
    assert report.trust_score == 60
    assert failure.details["error"] == (
        "Output validator must return OutputValidationResult."
    )
