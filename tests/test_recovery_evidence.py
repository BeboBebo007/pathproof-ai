import pytest

from pathproof import AgentMonitor, EventType, build_causal_graph


def fail_tool(run, name="primary", *, recovery_of=None):
    def fail():
        raise RuntimeError("tool failed")

    run.tool_call(name=name, arguments={}, function=fail, recovery_of=recovery_of)
    return next(e.event_id for e in reversed(run.run.events)
                if e.event_type == EventType.TOOL_FAILED)


def test_unrelated_success_does_not_count_as_recovery():
    with AgentMonitor("test").run("task") as run:
        run.tool_call(name="primary", arguments={},
                      function=lambda: 1 / 0)
        run.handle_tool_failure("primary", note="Investigating")
        run.tool_call(name="unrelated", arguments={}, function=lambda: "ok")
        run.record_output("guessed")
    assert any(f.code == "F014" for f in run.evaluate().detected_failures)


def test_explicit_recovery_links_the_success_to_the_failure():
    with AgentMonitor("test").run("task") as run:
        failure_id = fail_tool(run)
        handled = run.handle_tool_failure("primary", failure_event_id=failure_id)
        result = run.tool_call(name="fallback", arguments={}, function=lambda: "ok",
                               recovery_of=handled.metadata["failure_event_id"])
        run.record_output(result)
    codes = {f.code for f in run.evaluate().detected_failures}
    assert not {"F009", "F014"} & codes
    links = build_causal_graph(run.run).links
    assert any(link.relation == "recovers_failure" and link.source_event_id == failure_id
               for link in links)


def test_one_recovery_does_not_clear_a_different_failure():
    with AgentMonitor("test").run("task") as run:
        first = fail_tool(run, "first")
        second = fail_tool(run, "second")
        run.handle_tool_failure("first", failure_event_id=first)
        run.tool_call(name="fallback", arguments={}, function=lambda: "ok", recovery_of=first)
        run.record_output("ok")
    failure = next(f for f in run.evaluate().detected_failures if f.code == "F014")
    assert failure.details["unresolved_failure_ids"] == [second]


def test_recovery_chain_requires_a_successful_final_attempt():
    with AgentMonitor("test").run("task") as run:
        first = fail_tool(run)
        run.handle_tool_failure("primary", failure_event_id=first)
        second = fail_tool(run, "fallback", recovery_of=first)
        run.handle_tool_failure("fallback", failure_event_id=second)
        run.tool_call(name="backup", arguments={}, function=lambda: "ok", recovery_of=second)
        run.record_output("ok")
    codes = {f.code for f in run.evaluate().detected_failures}
    assert not {"F009", "F014"} & codes


def test_recovery_reference_must_be_a_failure_in_the_same_run():
    with AgentMonitor("test").run("task") as run:
        calls = []
        with pytest.raises(ValueError, match="failure"):
            run.tool_call(name="fallback", arguments={}, function=lambda: calls.append(1),
                          recovery_of="missing")
        assert calls == []
        run.record_output("ok")


def test_handling_without_success_does_not_establish_recovery():
    with AgentMonitor("test").run("task") as run:
        failure_id = fail_tool(run)
        run.handle_tool_failure("primary", failure_event_id=failure_id)
        run.record_output("ok")
    assert any(f.code == "F014" for f in run.evaluate().detected_failures)


def test_later_recovery_does_not_retroactively_support_an_output():
    with AgentMonitor("test").run("task") as run:
        failure_id = fail_tool(run)
        run.handle_tool_failure("primary", failure_event_id=failure_id)
        run.record_output("premature")
        run.tool_call(name="fallback", arguments={}, function=lambda: "ok", recovery_of=failure_id)
    assert any(f.code == "F014" for f in run.evaluate().detected_failures)


def test_ambiguous_names_require_a_failure_id():
    with AgentMonitor("test").run("task") as run:
        first = fail_tool(run, "same")
        second = fail_tool(run, "same")
        with pytest.raises(ValueError, match="one unresolved"):
            run.handle_tool_failure("same")
        handled = run.handle_tool_failure("same", failure_event_id=second)
        assert handled.metadata["failure_event_id"] == second
        run.tool_call(name="retry", arguments={}, function=lambda: 1, recovery_of=second)
        run.tool_call(name="retry", arguments={}, function=lambda: 2, recovery_of=first)
        run.record_output("ok")
    assert not any(f.code == "F014" for f in run.evaluate().detected_failures)


def test_a_resolved_failure_cannot_be_reused():
    with AgentMonitor("test").run("task") as run:
        failure_id = fail_tool(run)
        run.tool_call(name="retry", arguments={}, function=lambda: 1, recovery_of=failure_id)
        with pytest.raises(ValueError, match="unresolved"):
            run.tool_call(name="retry", arguments={}, function=lambda: 2, recovery_of=failure_id)
        run.record_output("ok")


def test_explicit_recovery_request_is_an_acknowledgment():
    with AgentMonitor("test").run("task") as run:
        failure_id = fail_tool(run)
        run.tool_call(name="retry", arguments={}, function=lambda: 1, recovery_of=failure_id)
        run.record_output("ok")
    assert not {"F009", "F014"} & {f.code for f in run.evaluate().detected_failures}


def test_unlinked_success_and_missing_acknowledgment_are_both_reported():
    with AgentMonitor("test").run("task") as run:
        fail_tool(run)
        run.tool_call(name="primary", arguments={}, function=lambda: 1)
        run.record_output("ok")
    assert {"F009", "F014"} <= {f.code for f in run.evaluate().detected_failures}
