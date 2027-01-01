from dataclasses import replace

import pytest

from pathproof import AgentMonitor, EventType, build_causal_graph
from pathproof.causality import unresolved_tool_failures


def test_duplicate_request_event_ids_are_ambiguous():
    with AgentMonitor("audit").run("task") as run:
        run.tool_call(name="search", arguments={}, function=lambda: 1)
        run.tool_call(name="search", arguments={}, function=lambda: 2)
        run.record_output("done")
    requests = [e for e in run.run.events if e.event_type == EventType.TOOL_REQUESTED]
    results = [e for e in run.run.events if e.event_type == EventType.TOOL_SUCCEEDED]
    events = [replace(e, event_id=requests[0].event_id) if e == requests[1] else
              replace(e, metadata={"request_event_id": requests[0].event_id}) if e == results[1]
              else e for e in run.run.events]
    graph = build_causal_graph(replace(run.run, events=events))
    assert not [link for link in graph.links if link.relation == "produces_result"]


def test_multiple_results_for_one_request_reject_all_ambiguous_links():
    with AgentMonitor("audit").run("task") as run:
        run.tool_call(name="search", arguments={}, function=lambda: 1)
        run.tool_call(name="search", arguments={}, function=lambda: 2)
        run.record_output("done")
    requests = [e for e in run.run.events if e.event_type == EventType.TOOL_REQUESTED]
    results = [e for e in run.run.events if e.event_type == EventType.TOOL_SUCCEEDED]
    events = [replace(e, metadata={"request_event_id": requests[0].event_id})
              if e == results[1] else e for e in run.run.events]
    graph = build_causal_graph(replace(run.run, events=events))
    assert not [link for link in graph.links if link.relation == "produces_result"]


def test_output_links_only_explicitly_declared_evidence():
    with AgentMonitor("audit").run("task") as run:
        run.record_step("check")
        run.tool_call(name="search", arguments={}, function=lambda: 1)
        run.tool_call(name="unrelated", arguments={}, function=lambda: 2)
        events = run.run.events
        step = next(e for e in events if e.event_type == EventType.STEP_COMPLETED)
        result = next(e for e in events if e.event_type == EventType.TOOL_SUCCEEDED)
        output = run.record_output("answer", evidence_event_ids=[step.event_id, result.event_id])
        unlinked = run.record_output("unlinked")
    links = build_causal_graph(run.run).links
    support = {(l.source_event_id, l.target_event_id, l.relation) for l in links
               if l.relation in {"supports_output", "contributes_to_output"}}
    assert support == {(step.event_id, output.event_id, "contributes_to_output"),
                       (result.event_id, output.event_id, "supports_output")}
    assert not any(l.target_event_id == unlinked.event_id for l in links
                   if l.relation in {"supports_output", "contributes_to_output"})


def test_output_rejects_invalid_evidence_ids():
    with AgentMonitor("other").run("other") as other:
        other_event = other.record_step("other")
    with AgentMonitor("audit").run("task") as run:
        step = run.record_step("check")
        for ids in (["unknown"], [other_event.event_id], [step.event_id, step.event_id],
                    [run.run.events[0].event_id]):
            with pytest.raises(ValueError):
                run.record_output("answer", evidence_event_ids=ids)
        run.record_output("done")


def test_ambiguous_request_cannot_establish_recovery():
    with AgentMonitor("audit").run("task") as run:
        run.tool_call(name="search", arguments={}, function=lambda: 1 / 0)
        failure = next(e for e in run.run.events if e.event_type == EventType.TOOL_FAILED)
        run.tool_call(name="search", arguments={}, function=lambda: 1, recovery_of=failure.event_id)
        run.record_output("done")
    requests = [e for e in run.run.events if e.event_type == EventType.TOOL_REQUESTED]
    success = next(e for e in run.run.events if e.event_type == EventType.TOOL_SUCCEEDED)
    events = [replace(e, event_id=requests[0].event_id) if e == requests[1] else
              replace(e, metadata={"request_event_id": requests[0].event_id}) if e == success
              else e for e in run.run.events]
    assert failure.event_id in unresolved_tool_failures(events)


def test_future_or_foreign_sources_do_not_support_an_output():
    with AgentMonitor("audit").run("task") as run:
        output = run.record_output("early")
        step = run.record_step("later")
    events = [replace(e, metadata={"evidence_event_ids": [step.event_id]})
              if e == output else e for e in run.run.events]
    graph = build_causal_graph(replace(run.run, events=events))
    assert not any(l.relation == "contributes_to_output" for l in graph.links)

    events = [replace(e, run_id="another-run") if e == step else e for e in events]
    graph = build_causal_graph(replace(run.run, events=events))
    assert not any(l.source_event_id == step.event_id for l in graph.links)


def test_unlinked_success_is_not_eligible_as_output_evidence():
    with AgentMonitor("audit").run("task") as run:
        run.tool_call(name="search", arguments={}, function=lambda: 1)
        success = run.run.events[-1]
        run.run.events[-1] = replace(success, metadata={})
        with pytest.raises(ValueError, match="Evidence"):
            run.record_output("answer", evidence_event_ids=[success.event_id])
        run.record_output("answer")


def test_request_and_result_must_have_matching_names_and_run_ids():
    with AgentMonitor("audit").run("task") as run:
        run.tool_call(name="search", arguments={}, function=lambda: 1)
        success = run.run.events[-1]
        run.record_output("answer")
    for changed in (replace(success, name="other"), replace(success, run_id="another-run")):
        events = [changed if e == success else e for e in run.run.events]
        links = build_causal_graph(replace(run.run, events=events)).links
        assert not any(l.relation == "produces_result" for l in links)
