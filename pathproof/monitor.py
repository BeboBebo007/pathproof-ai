from __future__ import annotations

from uuid import uuid4

from .context import RunContext
from .models import AgentRun, EventType, utc_now
from .policy import Policy
from .storage import MemoryStorage


class AgentMonitor:
    def __init__(
        self,
        agent_name: str,
        version: str = "0.1.0",
        policy: Policy | None = None,
        storage=None,
    ):
        if not agent_name.strip():
            raise ValueError("agent_name must not be empty.")
        self.agent_name = agent_name
        self.version = version
        self.policy = policy or Policy()
        self.storage = storage or MemoryStorage()

    def run(self, task: str, metadata: dict | None = None) -> RunContext:
        run = AgentRun(
            run_id=f"run_{uuid4().hex}",
            agent_name=self.agent_name,
            agent_version=self.version,
            task=task,
            started_at=utc_now(),
            metadata=metadata or {},
        )
        context = RunContext(run, self.policy, self.storage)
        context._record(EventType.RUN_STARTED, metadata={"task": task})
        return context
