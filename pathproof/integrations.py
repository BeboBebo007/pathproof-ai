"""Dependency-free observation bridge for external agent frameworks.

These observations are not policy enforcement or verified tool outcomes.
"""
from typing import Any


def observe_external_step(run: Any, framework: str, name: str, *, completed: bool = True):
    return run.record_external_step(name, framework=framework, completed=completed)
