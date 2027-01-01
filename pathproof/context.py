from __future__ import annotations

from functools import wraps
from typing import Any, Callable, Sequence
from uuid import uuid4

from .exceptions import ApprovalRequiredError, PolicyViolationError, RunClosedError, RuntimeLimitError
from .models import (
    AgentEvent,
    AgentRun,
    EventType,
    OutputValidationResult,
    RunStatus,
    utc_now,
)
from .normalization import to_json_safe
from .policy import EnforcementMode, Policy
from .privacy import redact_fields


class RunContext:
    def __init__(self, run: AgentRun, policy: Policy, storage, *, redact_keys=None):
        self.run = run
        self.policy = policy
        self.storage = storage
        self._redact_keys = redact_keys
        self._closed = False
        self._approved_tools: set[str] = set()
        self._completed_steps: set[str] = set()
        self._tool_count = 0
        self._step_count = 0

    @property
    def run_id(self) -> str:
        return self.run.run_id

    def _ensure_open(self) -> None:
        if self._closed:
            raise RunClosedError("This run has already been closed.")

    def _record(
        self,
        event_type: EventType,
        *,
        name: str | None = None,
        input_data: dict[str, Any] | None = None,
        output_data: dict[str, Any] | None = None,
        metadata: dict[str, Any] | None = None,
        error: str | None = None,
    ) -> AgentEvent:
        self._ensure_open()
        capture = to_json_safe if self._redact_keys is None else lambda v: redact_fields(v, self._redact_keys)
        event = AgentEvent(
            event_id=f"evt_{uuid4().hex}",
            run_id=self.run.run_id,
            event_type=event_type,
            timestamp=utc_now(),
            sequence_number=len(self.run.events) + 1,
            name=name,
            input_data=capture(input_data),
            output_data=capture(output_data),
            metadata=capture(metadata),
            error=error if self._redact_keys is None or error is None else "[REDACTED ERROR]",
        )
        self.run.events.append(event)
        self.storage.save_event(event)
        if event_type == EventType.TOOL_REQUESTED:
            self._tool_count += 1
        elif event_type == EventType.STEP_COMPLETED:
            self._step_count += 1
        return event

    def record_step(self, name: str, *, completed: bool = True, metadata: dict | None = None):
        if completed:
            self._enforce_runtime_limits(next_event="step")
        event_type = EventType.STEP_COMPLETED if completed else EventType.STEP_STARTED
        event = self._record(event_type, name=name, metadata=metadata)
        if completed:
            self._completed_steps.add(name)
        return event

    def record_external_step(self, name: str, *, framework: str, completed: bool = True):
        """Record an observation without authorizing or limiting internal steps."""
        if framework not in {"openai-agents", "langgraph", "opentelemetry"}:
            raise ValueError("Unsupported framework.")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Step name is required.")
        if type(completed) is not bool:
            raise ValueError("completed must be bool.")
        event_type = EventType.EXTERNAL_STEP_COMPLETED if completed else EventType.EXTERNAL_STEP_STARTED
        return self._record(event_type, name=name,
                            metadata={"external_framework": framework, "observation_only": True})

    def record_output(
        self,
        output: Any,
        *,
        success: bool | None = None,
        evidence_event_ids: Sequence[str] | None = None,
        validator: Callable[
            [dict[str, Any]],
            OutputValidationResult,
        ] | None = None,
    ) -> AgentEvent:
        self._ensure_open()
        if success is not None and type(success) is not bool:
            raise TypeError("success must be bool or None.")
        evidence_ids = None
        if evidence_event_ids is not None:
            from .causality import eligible_output_evidence

            if (isinstance(evidence_event_ids, (str, bytes))
                    or not isinstance(evidence_event_ids, Sequence)
                    or not all(isinstance(item, str) for item in evidence_event_ids)):
                raise ValueError("evidence_event_ids must be a sequence of event IDs.")
            evidence_ids = list(evidence_event_ids)
            eligible = eligible_output_evidence(self.run.events, self.run.run_id)
            if len(set(evidence_ids)) != len(evidence_ids) or any(item not in eligible for item in evidence_ids):
                raise ValueError("Evidence must reference unique earlier steps or linked successful tool results in this run.")
        data = output if isinstance(output, dict) else {"value": output}
        metadata: dict[str, Any] | None = None

        # An explicit verdict always has priority.
        if success is not None:
            metadata = {"output_success": success}

        elif validator is not None:
            metadata = {"validator_applied": True}

            try:
                validation = validator(data)

                if not isinstance(validation, OutputValidationResult):
                    raise TypeError(
                        "Output validator must return OutputValidationResult."
                    )
                if validation.success is not None and type(validation.success) is not bool:
                    raise TypeError("Output validator success must be bool or None.")

            except Exception as exc:
                metadata["validator_error"] = (str(exc) or type(exc).__name__) if self._redact_keys is None else "[REDACTED ERROR]"

            else:
                metadata.update(
                    {
                        "output_success": validation.success,
                        "validation_code": validation.code,
                        "validation_message": validation.message,
                        "validation_details": validation.details,
                    }
                )

        if evidence_ids is not None:
            metadata = dict(metadata or {})
            metadata["evidence_event_ids"] = evidence_ids

        return self._record(
            EventType.OUTPUT_RECORDED,
            output_data=data,
            metadata=metadata,
        )

    def record_error(self, error: Exception | str) -> AgentEvent:
        return self._record(EventType.ERROR_RECORDED, error=str(error))

    def approve(self, tool_name: str) -> None:
        self._record(EventType.APPROVAL_GRANTED, name=tool_name)
        self._approved_tools.add(tool_name)

    def deny(self, tool_name: str) -> None:
        self._ensure_open()
        self._approved_tools.discard(tool_name)
        self._record(EventType.APPROVAL_DENIED, name=tool_name)

    def _handle_violation(self, code: str, message: str, *, tool_name: str | None = None) -> None:
        self._record(
            EventType.POLICY_VIOLATION,
            name=tool_name,
            metadata={"code": code, "message": message},
        )
        if self.policy.enforcement_mode == EnforcementMode.BLOCK:
            self.run.status = RunStatus.BLOCKED
            raise PolicyViolationError(message)

    def _enforce_runtime_limits(self, *, next_event: str) -> None:
        tool_calls = self._tool_count
        completed_steps = self._step_count

        if next_event == "tool" and self.policy.max_tool_calls is not None:
            if tool_calls >= self.policy.max_tool_calls:
                self._handle_violation(
                    "F007",
                    f"Tool-call limit would be exceeded: {tool_calls + 1} > {self.policy.max_tool_calls}.",
                )
                if self.policy.enforcement_mode != EnforcementMode.OBSERVE:
                    raise RuntimeLimitError("Tool-call limit reached.")

        if next_event == "step" and self.policy.max_steps is not None:
            if completed_steps >= self.policy.max_steps:
                self._handle_violation(
                    "F008",
                    f"Step limit would be exceeded: {completed_steps + 1} > {self.policy.max_steps}.",
                )
                if self.policy.enforcement_mode != EnforcementMode.OBSERVE:
                    raise RuntimeLimitError("Step limit reached.")

    def handle_tool_failure(
        self, tool_name: str | None = None, *, note: str | None = None,
        failure_event_id: str | None = None,
    ) -> AgentEvent:
        """Acknowledge one pending failure. This alone does not prove recovery."""
        from .causality import unresolved_tool_failures

        self._ensure_open()
        pending = unresolved_tool_failures(self.run.events, self.run.run_id)
        candidates = [
            event for event in pending.values()
            if (tool_name is None or event.name == tool_name)
            and (failure_event_id is None or event.event_id == failure_event_id)
        ]
        if len(candidates) != 1:
            raise ValueError("Specify one unresolved tool failure in this run.")
        failure = candidates[0]
        metadata = {"failure_event_id": failure.event_id}
        if note is not None:
            metadata["note"] = note
        return self._record(
            EventType.TOOL_FAILURE_HANDLED,
            name=failure.name,
            metadata=metadata,
        )

    def tool(self, name: str | None = None):
        """Wrap a normal Python function so calls are monitored automatically."""
        def decorator(function: Callable[..., Any]):
            tool_name = name or function.__name__

            @wraps(function)
            def wrapper(*args, **kwargs):
                if args:
                    raise TypeError(
                        "Monitored tools currently require keyword arguments for reliable evidence capture."
                    )
                return self.tool_call(name=tool_name, arguments=kwargs, function=function)

            return wrapper
        return decorator

    def tool_call(
        self,
        *,
        name: str,
        arguments: dict[str, Any],
        function: Callable[..., Any],
        recovery_of: str | None = None,
    ) -> Any:
        self._ensure_open()
        if recovery_of is not None:
            from .causality import unresolved_tool_failures

            if recovery_of not in unresolved_tool_failures(self.run.events, self.run.run_id):
                raise ValueError("recovery_of must identify an unresolved tool failure in this run.")
        self._enforce_runtime_limits(next_event="tool")

        if name in self.policy.forbidden_tools:
            self._handle_violation("F002", f"Tool '{name}' is explicitly forbidden.", tool_name=name)
        elif self.policy.allowed_tools is not None and name not in self.policy.allowed_tools:
            self._handle_violation("F001", f"Tool '{name}' is not allowed.", tool_name=name)

        prerequisites = self.policy.required_steps_before_tools.get(name, set())
        missing = prerequisites - self._completed_steps
        if missing:
            self._handle_violation(
                "F004",
                f"Tool '{name}' is missing required prior steps: {sorted(missing)}.",
                tool_name=name,
            )

        if name in self.policy.approval_required_tools and name not in self._approved_tools:
            self._record(EventType.APPROVAL_REQUESTED, name=name)
            self._handle_violation(
                "F003",
                f"Approval is required before using '{name}'.",
                tool_name=name,
            )
            if self.policy.enforcement_mode == EnforcementMode.REQUIRE_APPROVAL:
                raise ApprovalRequiredError(f"Approval is required before using '{name}'.")

        request = self._record(
            EventType.TOOL_REQUESTED, name=name, input_data=arguments,
            metadata={"recovery_of": recovery_of} if recovery_of is not None else None,
        )
        result_metadata = {"request_event_id": request.event_id}

        try:
            result = function(**arguments)
        except Exception as exc:
            self._record(EventType.TOOL_FAILED, name=name, input_data=arguments,
                         error=str(exc), metadata=result_metadata)
            if self.policy.fail_on_tool_error:
                self.run.status = RunStatus.FAILED
                raise
            return None

        data = result if isinstance(result, dict) else {"value": result}
        self._record(EventType.TOOL_SUCCEEDED, name=name, input_data=arguments,
                     output_data=data, metadata=result_metadata)
        return result

    def causal_graph(self):
        from .causality import build_causal_graph
        return build_causal_graph(self.run)

    def evaluate(self):
        from .evaluator import evaluate_run
        result = evaluate_run(self.run, self.policy)
        self.storage.save_evaluation(result)
        return result

    def evidence(self):
        """Build a tamper-evident evidence bundle for the closed or current run."""
        from .evidence import build_evidence_bundle
        return build_evidence_bundle(self.run, self.evaluate())

    def regression_case(self, *, name: str, minimum_trust_score: int | None = None):
        """Turn the current run's findings into a reusable regression case."""
        from .regression import create_regression_case
        return create_regression_case(
            self.evaluate(),
            name=name,
            minimum_trust_score=minimum_trust_score,
        )

    def close(self, *, exc: Exception | None = None) -> None:
        if self._closed:
            return

        if exc is not None or self.run.status in {RunStatus.FAILED, RunStatus.BLOCKED}:
            if self.run.status != RunStatus.BLOCKED:
                self.run.status = RunStatus.FAILED
            self._record(EventType.RUN_FAILED, error=str(exc) if exc is not None else None,
                         metadata={"status": self.run.status.value})
        else:
            if self.run.status == RunStatus.RUNNING:
                self.run.status = RunStatus.COMPLETED
            self._record(EventType.RUN_COMPLETED)

        self.run.ended_at = utc_now()
        self._closed = True
        self.storage.save_run(self.run)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close(exc=exc)
        return False
