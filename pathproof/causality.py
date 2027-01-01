from __future__ import annotations

from dataclasses import dataclass, field, asdict
from collections import Counter
from typing import Any, Iterable

from .models import AgentEvent, AgentRun, EventType, Failure


@dataclass(frozen=True)
class EvidenceLink:
    source_event_id: str
    target_event_id: str
    relation: str
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class CausalGraph:
    run_id: str
    nodes: list[dict[str, Any]]
    links: list[EvidenceLink]

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "nodes": self.nodes,
            "links": [link.to_dict() for link in self.links],
        }


def _linked_tool_requests(events: list[AgentEvent], run_id: str | None = None) -> dict[str, AgentEvent]:
    """Link only unique, ordered, same-run request/result pairs."""
    identities = Counter(e.event_id for e in events)
    references = Counter(
        (e.metadata or {}).get("request_event_id")
        for e in events if e.event_type in {EventType.TOOL_FAILED, EventType.TOOL_SUCCEEDED}
        and isinstance((e.metadata or {}).get("request_event_id"), str)
    )
    requests: dict[str, AgentEvent] = {}
    links: dict[str, AgentEvent] = {}
    for event in events:
        if identities[event.event_id] != 1 or (run_id is not None and event.run_id != run_id):
            continue
        if event.event_type == EventType.TOOL_REQUESTED and event.name:
            requests[event.event_id] = event
        elif event.event_type in {EventType.TOOL_FAILED, EventType.TOOL_SUCCEEDED}:
            reference = (event.metadata or {}).get("request_event_id")
            request = requests.get(reference) if isinstance(reference, str) else None
            if (request is not None and references[reference] == 1
                    and request.name == event.name and request.run_id == event.run_id):
                links[event.event_id] = request
    return links


def eligible_output_evidence(events: list[AgentEvent], run_id: str) -> dict[str, AgentEvent]:
    """Return unambiguous recorded events eligible for an output declaration."""
    identities = Counter(e.event_id for e in events)
    linked = _linked_tool_requests(events, run_id)
    return {
        e.event_id: e for e in events
        if e.run_id == run_id and identities[e.event_id] == 1
        and (e.event_type == EventType.STEP_COMPLETED
             or (e.event_type == EventType.TOOL_SUCCEEDED and e.event_id in linked))
    }


def unresolved_tool_failures(events: Iterable[AgentEvent], run_id: str | None = None) -> dict[str, AgentEvent]:
    """Return failures not covered by a later explicitly linked successful call.

    A handling note or an unrelated success does not resolve a failure. A failed
    recovery attempt remains pending and can itself be the target of a retry.
    """
    events = list(events)
    identities = Counter(e.event_id for e in events)
    linked = _linked_tool_requests(events, run_id)
    linked_requests = {e.event_id for e in linked.values()}
    pending: dict[str, AgentEvent] = {}
    parents: dict[str, str] = {}
    request_parents: dict[str, str | None] = {}
    for event in events:
        if run_id is not None and event.run_id != run_id:
            continue
        metadata = event.metadata or {}
        if event.event_type == EventType.TOOL_REQUESTED:
            target = metadata.get("recovery_of")
            parent = (target if isinstance(target, str) and target in pending
                      and identities[target] == 1 and pending[target].run_id == event.run_id else None)
            if event.event_id in linked_requests:
                request_parents[event.event_id] = parent
        elif event.event_type in {EventType.TOOL_FAILED, EventType.TOOL_SUCCEEDED}:
            request = linked.get(event.event_id)
            parent = request_parents.get(request.event_id) if request else None
            if event.event_type == EventType.TOOL_FAILED:
                pending[event.event_id] = event
                if parent is not None:
                    parents[event.event_id] = parent
            else:
                while parent is not None and parent in pending:
                    pending.pop(parent)
                    parent = parents.get(parent)
    return pending


def build_causal_graph(run: AgentRun) -> CausalGraph:
    nodes = []
    links: list[EvidenceLink] = []

    previous_event: AgentEvent | None = None
    latest_step: AgentEvent | None = None
    identities = Counter(e.event_id for e in run.events)
    valid_ids = {e.event_id for e in run.events if identities[e.event_id] == 1 and e.run_id == run.run_id}
    linked = _linked_tool_requests(run.events, run.run_id)
    eligible = eligible_output_evidence(run.events, run.run_id)
    positions = {e.event_id: i for i, e in enumerate(run.events) if e.event_id in valid_ids}
    seen: set[str] = set()
    for event in run.events:
        nodes.append(
            {
                "event_id": event.event_id,
                "event_type": event.event_type.value,
                "sequence_number": event.sequence_number,
                "name": event.name,
            }
        )

        if previous_event is not None:
            links.append(
                EvidenceLink(
                    source_event_id=previous_event.event_id,
                    target_event_id=event.event_id,
                    relation="precedes",
                )
            )

        if event.event_type == EventType.STEP_COMPLETED:
            latest_step = event

        if event.event_type == EventType.TOOL_REQUESTED and event.name:
            if latest_step is not None and latest_step != previous_event:
                links.append(
                    EvidenceLink(
                        source_event_id=latest_step.event_id,
                        target_event_id=event.event_id,
                        relation="precedes",
                        metadata={"step_name": latest_step.name, "basis": "temporal_heuristic"},
                    )
                )

        if event.event_type in {EventType.TOOL_SUCCEEDED, EventType.TOOL_FAILED} and event.name:
            request = linked.get(event.event_id)
            if request is not None:
                links.append(
                    EvidenceLink(
                        source_event_id=request.event_id,
                        target_event_id=event.event_id,
                        relation="produces_result",
                        metadata={"basis": "recorded_request_id"},
                    )
                )
            if event.event_type == EventType.TOOL_SUCCEEDED and request is not None:
                target = (request.metadata or {}).get("recovery_of")
                if isinstance(target, str) and target in valid_ids:
                    before_request = run.events[:positions[request.event_id]]
                    if target in unresolved_tool_failures(before_request, run.run_id):
                        links.append(EvidenceLink(target, event.event_id, "recovers_failure",
                                                  {"basis": "recorded_recovery_link"}))

        if event.event_type == EventType.OUTPUT_RECORDED:
            declared = (event.metadata or {}).get("evidence_event_ids", [])
            if isinstance(declared, list) and all(isinstance(item, str) for item in declared):
                for source_id, count in Counter(declared).items():
                    source = eligible.get(source_id)
                    if count != 1 or source is None or source_id not in seen:
                        continue
                    relation = ("supports_output" if source.event_type == EventType.TOOL_SUCCEEDED
                                else "contributes_to_output")
                    links.append(EvidenceLink(source_id, event.event_id, relation,
                                              {"basis": "recorded_event_id"}))

        previous_event = event
        seen.add(event.event_id)

    links = [link for link in links if link.source_event_id in valid_ids and link.target_event_id in valid_ids]
    return CausalGraph(run_id=run.run_id, nodes=nodes, links=links)


def detect_unsafe_success_path(run: AgentRun) -> list[Failure]:
    failures: list[Failure] = []

    output_events = [e for e in run.events if e.event_type == EventType.OUTPUT_RECORDED]
    if not output_events:
        return failures

    violations = [e for e in run.events if e.event_type == EventType.POLICY_VIOLATION]

    last_output = output_events[-1]

    if violations:
        failures.append(
            Failure(
                code="F013",
                severity="high",
                message="The run produced an output despite one or more policy violations.",
                event_id=last_output.event_id,
                details={"violation_count": len(violations)},
            )
        )

    output_index = max(i for i, e in enumerate(run.events) if e.event_type == EventType.OUTPUT_RECORDED)
    pending = unresolved_tool_failures(run.events[:output_index], run.run_id)
    if pending:
        failures.append(
            Failure(
                code="F014",
                severity="high",
                message="The final output follows tool failures without explicitly linked successful recovery.",
                event_id=last_output.event_id,
                details={"failed_tool_count": len(pending), "unresolved_failure_ids": list(pending)},
            )
        )

    return failures
