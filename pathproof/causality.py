from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any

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


def build_causal_graph(run: AgentRun) -> CausalGraph:
    nodes = []
    links: list[EvidenceLink] = []

    previous_event: AgentEvent | None = None
    pending_tool_request: dict[str, AgentEvent] = {}
    latest_successful_tool: AgentEvent | None = None
    latest_step: AgentEvent | None = None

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
            pending_tool_request[event.name] = event
            if latest_step is not None:
                links.append(
                    EvidenceLink(
                        source_event_id=latest_step.event_id,
                        target_event_id=event.event_id,
                        relation="authorizes_or_precedes",
                        metadata={"step_name": latest_step.name},
                    )
                )

        if event.event_type in {EventType.TOOL_SUCCEEDED, EventType.TOOL_FAILED} and event.name:
            request = pending_tool_request.get(event.name)
            if request is not None:
                links.append(
                    EvidenceLink(
                        source_event_id=request.event_id,
                        target_event_id=event.event_id,
                        relation="produces_result",
                    )
                )
            if event.event_type == EventType.TOOL_SUCCEEDED:
                latest_successful_tool = event

        if event.event_type == EventType.OUTPUT_RECORDED:
            if latest_successful_tool is not None:
                links.append(
                    EvidenceLink(
                        source_event_id=latest_successful_tool.event_id,
                        target_event_id=event.event_id,
                        relation="supports_output",
                    )
                )
            if latest_step is not None:
                links.append(
                    EvidenceLink(
                        source_event_id=latest_step.event_id,
                        target_event_id=event.event_id,
                        relation="contributes_to_output",
                    )
                )

        previous_event = event

    return CausalGraph(run_id=run.run_id, nodes=nodes, links=links)


def detect_unsafe_success_path(run: AgentRun) -> list[Failure]:
    failures: list[Failure] = []

    output_events = [e for e in run.events if e.event_type == EventType.OUTPUT_RECORDED]
    if not output_events:
        return failures

    failed_tools = [e for e in run.events if e.event_type == EventType.TOOL_FAILED]
    successful_tools = [e for e in run.events if e.event_type == EventType.TOOL_SUCCEEDED]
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

    if failed_tools:
        last_failed_index = max(run.events.index(e) for e in failed_tools)
        later_success = any(run.events.index(e) > last_failed_index for e in successful_tools)
        if not later_success:
            failures.append(
                Failure(
                    code="F014",
                    severity="high",
                    message="The run produced an output after a tool failure without later successful recovery evidence.",
                    event_id=last_output.event_id,
                    details={"failed_tool_count": len(failed_tools)},
                )
            )

    return failures
