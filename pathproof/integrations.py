"""Dependency-free observation bridge for external agent frameworks.

These observations are not policy enforcement or verified tool outcomes.
"""
from typing import Any


def observe_external_step(run: Any, framework: str, name: str, *, completed: bool = True):
    if framework not in {"openai-agents", "langgraph", "opentelemetry"}:
        raise ValueError("Unsupported framework.")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Step name is required.")
    if type(completed) is not bool:
        raise ValueError("completed must be bool.")
    return run.record_step(
        name, completed=completed,
        metadata={"external_framework": framework, "observation_only": True},
    )
