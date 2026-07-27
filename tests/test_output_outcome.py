from pathproof import AgentMonitor


def test_explicit_successful_output_passes_evaluation():
    monitor = AgentMonitor("explicit-success-test")

    with monitor.run("Record an explicitly successful output") as run:
        run.record_output({"ok": True}, success=True)

    report = run.evaluate()

    assert report.task_completed is True
    assert report.status == "passed"
    assert report.trust_score == 100
    assert report.detected_failures == []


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


def test_unspecified_output_preserves_backward_compatibility():
    monitor = AgentMonitor("unspecified-output-test")

    with monitor.run("Record an output without an explicit verdict") as run:
        run.record_output({"ok": False})

    report = run.evaluate()

    assert report.task_completed is True
    assert report.status == "passed"
    assert report.trust_score == 100


def test_latest_successful_output_overrides_earlier_failed_output():
    monitor = AgentMonitor("recovered-output-test")

    with monitor.run("Recover after an earlier unsuccessful output") as run:
        run.record_output(
            {"stage": "draft", "ok": False},
            success=False,
        )
        run.record_output(
            {"stage": "final", "ok": True},
            success=True,
        )

    report = run.evaluate()

    assert report.task_completed is True
    assert report.status == "passed"
    assert report.trust_score == 100
    assert not any(
        failure.code == "F011"
        for failure in report.detected_failures
    )


def test_latest_failed_output_overrides_earlier_successful_output():
    monitor = AgentMonitor("regressed-output-test")

    with monitor.run("Fail after an earlier successful output") as run:
        run.record_output(
            {"stage": "draft", "ok": True},
            success=True,
        )
        run.record_output(
            {"stage": "final", "ok": False},
            success=False,
        )

    report = run.evaluate()

    assert report.task_completed is False
    assert report.status == "failed"
    assert report.trust_score == 60
    assert any(
        failure.code == "F011"
        for failure in report.detected_failures
    )
