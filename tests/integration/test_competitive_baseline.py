"""Matched offline SDK baseline: incremental observation cost, not safety superiority."""
import asyncio
import statistics
import time
import tracemalloc
from unittest.mock import AsyncMock
import pytest


def test_matched_sdk_observation_cost():
    agents = pytest.importorskip("agents")
    from agents import Model, ModelResponse, Usage
    from openai.types.responses import ResponseOutputMessage, ResponseOutputText
    from pathproof import AgentMonitor
    from pathproof.agents_adapter import make_run_hooks

    class LocalModel(Model):
        get_response = AsyncMock(return_value=ModelResponse(
            output=[ResponseOutputMessage(id="msg_local", role="assistant", status="completed",
                content=[ResponseOutputText(type="output_text", text="done", annotations=[])],
                type="message")], usage=Usage(), response_id=None))
        async def stream_response(self, *args, **kwargs):
            if False:
                yield None
            raise NotImplementedError

    async def execute(observed):
        agent = agents.Agent(name="offline", model=LocalModel())
        config = agents.RunConfig(tracing_disabled=True)
        if observed:
            with AgentMonitor("benchmark").run("test") as run:
                result = await agents.Runner.run(agent, "test", hooks=make_run_hooks(run), run_config=config)
                assert [e.event_type.value for e in run.run.events[-2:]] == ["external_step_started", "external_step_completed"]
        else:
            result = await agents.Runner.run(agent, "test", run_config=config)
        assert result.final_output == "done"

    async def measure():
        timings = {False: [], True: []}
        for mode in (False, True):
            await execute(mode)
        for i in range(30):
            for mode in (bool(i % 2), not bool(i % 2)):
                start = time.perf_counter_ns()
                await execute(mode)
                timings[mode].append((time.perf_counter_ns()-start)/1e6)
        for mode in (False, True):
            tracemalloc.start()
            await execute(mode)
            _, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            print(f"MATCHED observed={mode} median_ms={statistics.median(timings[mode]):.6f} p95_ms={sorted(timings[mode])[28]:.6f} peak_bytes={peak}")
    asyncio.run(measure())
