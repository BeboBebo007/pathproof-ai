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


def test_agents_runner_offline():
    agents = pytest.importorskip("agents")
    from unittest.mock import AsyncMock
    from agents import Model, ModelResponse, Usage
    from openai.types.responses import ResponseOutputMessage, ResponseOutputText
    from pathproof.agents_adapter import make_run_hooks

    class LocalModel(Model):
        get_response = AsyncMock(return_value=ModelResponse(
            output=[ResponseOutputMessage(id="msg_local", role="assistant", status="completed",
                content=[ResponseOutputText(type="output_text", text="done", annotations=[])],
                type="message")],
            usage=Usage(), response_id=None))
        async def stream_response(self, *args, **kwargs):
            if False:
                yield None
            raise NotImplementedError

    with AgentMonitor("test").run("task") as run:
        agent = agents.Agent(name="offline", model=LocalModel())
        result = asyncio.run(agents.Runner.run(agent, "test", hooks=make_run_hooks(run),
            run_config=agents.RunConfig(tracing_disabled=True)))
        assert result.final_output == "done"
        assert [e.event_type.value for e in run.run.events[-2:]] == ["external_step_started", "external_step_completed"]


def test_cached_hooks_keep_runs_isolated():
    agents = pytest.importorskip("agents")
    from pathproof.agents_adapter import make_run_hooks
    with AgentMonitor("first").run("first") as first, AgentMonitor("second").run("second") as second:
        a, b = make_run_hooks(first), make_run_hooks(second)
        assert type(a) is type(b)
        assert a is not b
        async def exercise():
            await a.on_agent_start(None, agents.Agent(name="one"))
            await b.on_agent_start(None, agents.Agent(name="two"))
        asyncio.run(exercise())
        assert first.run.events[-1].name == "one"
        assert second.run.events[-1].name == "two"
