import asyncio
from types import SimpleNamespace
import pytest
from pathproof import AgentMonitor


def test_otel_real_span():
    pytest.importorskip("opentelemetry.sdk.trace")
    from opentelemetry.sdk.trace import TracerProvider
    from pathproof.otel_adapter import make_span_processor
    with AgentMonitor("test").run("task") as run:
        provider = TracerProvider()
        provider.add_span_processor(make_span_processor(run))
        with provider.get_tracer("test").start_as_current_span("local"):
            pass
        provider.shutdown()
        assert run.run.events[-1].metadata["external_framework"] == "opentelemetry"


def test_agents_real_hooks_class():
    agents = pytest.importorskip("agents")
    from pathproof.agents_adapter import make_run_hooks
    with AgentMonitor("test").run("task") as run:
        hooks = make_run_hooks(run)
        from typing import get_origin
        assert isinstance(hooks, get_origin(agents.RunHooks) or agents.RunHooks)
        agent = agents.Agent(name="local")
        async def exercise():
            await hooks.on_agent_start(None, agent)
            await hooks.on_agent_end(None, agent, "done")
        asyncio.run(exercise())
        assert [e.event_type.value for e in run.run.events[-2:]] == ["external_step_started", "external_step_completed"]
