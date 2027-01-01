from pathproof import AgentMonitor, Policy, EnforcementMode
from pathproof.causality import build_causal_graph


def test_causal_graph_contains_tool_result_and_output_links():
    monitor = AgentMonitor("demo")
    with monitor.run("task") as run:
        run.record_step("verify")
        result = run.tool_call(
            name="search",
            arguments={"q": "x"},
            function=lambda q: {"answer": 1},
        )
        run.record_output(result)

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
