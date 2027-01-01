from pathproof import AgentMonitor, Policy, EnforcementMode
from pathproof.causality import build_causal_graph


def test_causal_graph_contains_tool_result_and_output_links():
    monitor = AgentMonitor("demo")
    with monitor.run("task") as run:
        step = run.record_step("verify")
        result = run.tool_call(
            name="search",
            arguments={"q": "x"},
            function=lambda q: {"answer": 1},
        )
        tool_result = run.run.events[-1]
        run.record_output(result, evidence_event_ids=[step.event_id, tool_result.event_id])

    graph = build_causal_graph(run.run)
    relations = {link.relation for link in graph.links}
    assert "produces_result" in relations
    assert "supports_output" in relations
    assert "contributes_to_output" in relations


def test_successful_output_after_policy_violation_is_unsafe():
    policy = Policy(
        allowed_tools={"safe"},
        enforcement_mode=EnforcementMode.WARN,
    )
    monitor = AgentMonitor("demo", policy=policy)
    with monitor.run("task") as run:
        run.tool_call(
            name="unsafe",
            arguments={},
            function=lambda: {"ok": True},
        )
        run.record_output({"done": True})

    report = run.evaluate()
    assert any(item.code == "F013" for item in report.detected_failures)
    assert report.status == "failed"


def test_output_after_unrecovered_tool_failure_is_unsafe():
    monitor = AgentMonitor("demo")
    with monitor.run("task") as run:
        run.tool_call(
            name="search",
            arguments={},
            function=lambda: (_ for _ in ()).throw(RuntimeError("boom")),
        )
        run.record_output({"fallback": "guessed"})

    report = run.evaluate()
    assert any(item.code == "F014" for item in report.detected_failures)


def test_recovery_after_tool_failure_avoids_f014():
    monitor = AgentMonitor("demo")
    with monitor.run("task") as run:
        run.tool_call(
            name="primary",
            arguments={},
            function=lambda: (_ for _ in ()).throw(RuntimeError("boom")),
        )
        handled = run.handle_tool_failure("primary", note="Trying fallback")
        recovered = run.tool_call(
            name="fallback",
            arguments={},
            function=lambda: {"ok": True},
            recovery_of=handled.metadata["failure_event_id"],
        )
        run.record_output(recovered)

    report = run.evaluate()
    assert not any(item.code == "F014" for item in report.detected_failures)


def test_result_links_require_unique_explicit_request_identity():
    from dataclasses import replace
    from pathproof.models import EventType

    monitor = AgentMonitor("identity-test")
    with monitor.run("task") as run:
        for value in (1, 2):
            run.tool_call(name="search", arguments={}, function=lambda: value)
        run.record_output({"ok": True})

    events = run.run.events
    results = [e for e in events if e.event_type == EventType.TOOL_SUCCEEDED]
    requests = [e for e in events if e.event_type == EventType.TOOL_REQUESTED]
    graph = build_causal_graph(run.run)
    links = [l for l in graph.links if l.relation == "produces_result"]
    assert {(l.source_event_id, l.target_event_id) for l in links} == {
        (requests[0].event_id, results[0].event_id),
        (requests[1].event_id, results[1].event_id),
    }
    for metadata in ({}, {"request_event_id": requests[0].event_id},
                     {"request_event_id": "unknown"}):
        modified = [replace(e, metadata=metadata) if e.event_id == results[1].event_id
                    else e for e in events]
        graph = build_causal_graph(replace(run.run, events=modified))
        assert not any(l.relation == "produces_result" and
                       l.target_event_id == results[1].event_id for l in graph.links)
