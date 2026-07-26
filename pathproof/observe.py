from __future__ import annotations

from functools import wraps

from .monitor import AgentMonitor


def observe(
    *,
    agent_name: str,
    version: str = "0.1.0",
    policy=None,
    storage=None,
    tags: dict[str, str] | None = None,
):
    monitor = AgentMonitor(
        agent_name=agent_name,
        version=version,
        policy=policy,
        storage=storage,
    )

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            with monitor.run(task=func.__name__, metadata={"tags": tags or {}}) as run:
                result = func(*args, **kwargs)
                run.record_output(result)
            wrapper.last_run = run
            wrapper.last_report = run.evaluate()
            return result

        wrapper.last_run = None
        wrapper.last_report = None
        return wrapper

    return decorator
