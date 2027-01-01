from __future__ import annotations

from dataclasses import dataclass, field, asdict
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


def unresolved_tool_failures(events: Iterable[AgentEvent]) -> dict[str, AgentEvent]:
    """Return failures not covered by a later explicitly linked successful call.

    A handling note or an unrelated success does not resolve a failure. A failed
    recovery attempt remains pending and can itself be the target of a retry.
    """
    pending: dict[str, AgentEvent] = {}
    parents: dict[str, str] = {}
    requests: dict[str, tuple[AgentEvent, str | None]] = {}
    for event in events:
        metadata = event.metadata or {}
        if event.event_type == EventType.TOOL_REQUESTED:
            target = metadata.get("recovery_of")
            parent = target if isinstance(target, str) and target in pending else None
            requests[event.event_id] = (event, parent)
        elif event.event_type in {EventType.TOOL_FAILED, EventType.TOOL_SUCCEEDED}:
            request_id = metadata.get("request_event_id")
            request = requests.pop(request_id, None) if isinstance(request_id, str) else None
            parent = request[1] if request and request[0].name == event.name else None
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
    latest_successful_tool: AgentEvent | None = None
    latest_step: AgentEvent | None = None

    requests_by_id: dict[str, AgentEvent] = {}
    for index, event in enumerate(run.events):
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
            requests_by_id[event.event_id] = event
            if latest_step is not None:
                links.append(
                    EvidenceLink(
                        source_event_id=latest_step.event_id,
                        target_event_id=event.event_id,
                        relation="authorizes_or_precedes",
                        metadata={"step_name": latest_step.name, "basis": "temporal_heuristic"},
                    )
                )

        if event.event_type in {EventType.TOOL_SUCCEEDED, EventType.TOOL_FAILED} and event.name:
            request_id = (event.metadata or {}).get("request_event_id")
            request = requests_by_id.get(request_id) if isinstance(request_id, str) else None
            if request is not None and request.name != event.name:
                request = None
            if request is not None:
                requests_by_id.pop(request.event_id)
            if request is not None:
                links.append(
                    EvidenceLink(
                        source_event_id=request.event_id,
                        target_event_id=event.event_id,
                        relation="produces_result",
                        metadata={"basis": "recorded_request_id"},
                    )
                )
            if event.event_type == EventType.TOOL_SUCCEEDED:
                latest_successful_tool = event
                target = (request.metadata or {}).get("recovery_of") if request else None
                if isinstance(target, str) and target in unresolved_tool_failures(run.events[:index]):
                    links.append(EvidenceLink(target, event.event_id, "recovers_failure"))

        if event.event_type == EventType.OUTPUT_RECORDED:
            if latest_successful_tool is not None:
                links.append(
                    EvidenceLink(
                        source_event_id=latest_successful_tool.event_id,
                        target_event_id=event.event_id,
                        relation="supports_output",
                        metadata={"basis": "temporal_heuristic"},
                    )
                )
            if latest_step is not None:
                links.append(
                    EvidenceLink(
                        source_event_id=latest_step.event_id,
                        target_event_id=event.event_id,
                        relation="contributes_to_output",
                        metadata={"basis": "temporal_heuristic"},
                    )
                )

        previous_event = event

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
    pending = unresolved_tool_failures(run.events[:output_index])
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
