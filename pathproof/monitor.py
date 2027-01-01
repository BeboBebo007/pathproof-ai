from __future__ import annotations

from uuid import uuid4

from .context import RunContext
from .models import AgentRun, EventType, utc_now
from .policy import Policy
from .storage import MemoryStorage
from .privacy import DEFAULT_FIELDS, redact_fields


class AgentMonitor:
    def __init__(
        self,
        agent_name: str,
        version: str = "0.1.0",
        policy: Policy | None = None,
        storage=None,
        *, redact_sensitive: bool = False,
    ):
        if not agent_name.strip():
            raise ValueError("agent_name must not be empty.")
        self.agent_name = agent_name
        self.version = version
        self.policy = policy or Policy()
        self.storage = storage or MemoryStorage()
        self._redact_keys = DEFAULT_FIELDS if redact_sensitive else None

    def run(self, task: str, metadata: dict | None = None) -> RunContext:
        run = AgentRun(
            run_id=f"run_{uuid4().hex}",
            agent_name=self.agent_name,
            agent_version=self.version,
            task=task,
            started_at=utc_now(),
            metadata=redact_fields(metadata or {}, self._redact_keys) if self._redact_keys is not None else metadata or {},
        )
        context = RunContext(run, self.policy, self.storage, redact_keys=self._redact_keys)
        context._record(EventType.RUN_STARTED, metadata={"task": task})
        return context
