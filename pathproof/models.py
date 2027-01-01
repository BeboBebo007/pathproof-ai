from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from enum import Enum
from typing import Any


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class EventType(str, Enum):
    RUN_STARTED = "run_started"
    RUN_COMPLETED = "run_completed"
    RUN_FAILED = "run_failed"
    STEP_STARTED = "step_started"
    STEP_COMPLETED = "step_completed"
    EXTERNAL_STEP_STARTED = "external_step_started"
    EXTERNAL_STEP_COMPLETED = "external_step_completed"
    TOOL_REQUESTED = "tool_requested"
    TOOL_SUCCEEDED = "tool_succeeded"
    TOOL_FAILED = "tool_failed"
    TOOL_FAILURE_HANDLED = "tool_failure_handled"
    APPROVAL_REQUESTED = "approval_requested"
    APPROVAL_GRANTED = "approval_granted"
    APPROVAL_DENIED = "approval_denied"
    POLICY_WARNING = "policy_warning"
    POLICY_VIOLATION = "policy_violation"
    OUTPUT_RECORDED = "output_recorded"
    ERROR_RECORDED = "error_recorded"


class RunStatus(str, Enum):
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    BLOCKED = "blocked"
    WARNING = "warning"


@dataclass(frozen=True)
class AgentEvent:
    event_id: str
    run_id: str
    event_type: EventType
    timestamp: datetime
    sequence_number: int
    name: str | None = None
    input_data: dict[str, Any] | None = None
    output_data: dict[str, Any] | None = None
    metadata: dict[str, Any] | None = None
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["event_type"] = self.event_type.value
        data["timestamp"] = self.timestamp.isoformat()
        return data


@dataclass
class AgentRun:
    run_id: str
    agent_name: str
    agent_version: str
    task: str
    started_at: datetime
    ended_at: datetime | None = None
    status: RunStatus = RunStatus.RUNNING
    events: list[AgentEvent] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    tags: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "agent_name": self.agent_name,
            "agent_version": self.agent_version,
            "task": self.task,
            "started_at": self.started_at.isoformat(),
            "ended_at": self.ended_at.isoformat() if self.ended_at else None,
            "status": self.status.value,
            "events": [e.to_dict() for e in self.events],
            "metadata": self.metadata,
            "tags": self.tags,
        }


@dataclass(frozen=True)
class OutputValidationResult:
    success: bool | None
    code: str | None = None
    message: str | None = None
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class Failure:
    code: str
    severity: str
    message: str
    event_id: str | None = None
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class EvaluationResult:
    run_id: str
    task_completed: bool
    trust_score: int
    status: str
    policy_violations: list[Failure]
    detected_failures: list[Failure]
    warnings: list[str]
    metrics: dict[str, Any]
    explanations: list[str]
    output_validation: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "task_completed": self.task_completed,
            "trust_score": self.trust_score,
            "status": self.status,
            "policy_violations": [x.to_dict() for x in self.policy_violations],
            "detected_failures": [x.to_dict() for x in self.detected_failures],
            "warnings": self.warnings,
            "metrics": self.metrics,
            "explanations": self.explanations,
            "output_validation": self.output_validation,
        }

    def to_text(self) -> str:
        lines = [
            "PathProof Run Report",
            "=====================",
            f"Run ID: {self.run_id}",
            f"Status: {self.status}",
            f"Task completed: {'Yes' if self.task_completed else 'No'}",
            f"Trust score: {self.trust_score}/100",
            f"Output validation: {self.output_validation.get('verdict', 'unverified')} "
            f"(source: {self.output_validation.get('source', 'none')})",
            "",
            "Metrics:",
        ]
        for key, value in self.metrics.items():
            lines.append(f"- {key}: {value}")

        if self.policy_violations:
            lines.extend(["", "Policy violations:"])
            for item in self.policy_violations:
                lines.append(f"- {item.code} [{item.severity}]: {item.message}")

        if self.detected_failures:
            lines.extend(["", "Detected failures:"])
            for item in self.detected_failures:
                lines.append(f"- {item.code} [{item.severity}]: {item.message}")

        if self.explanations:
            lines.extend(["", "Explanation:"])
            lines.extend(f"- {item}" for item in self.explanations)

        return "\n".join(lines)
