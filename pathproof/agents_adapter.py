"""Optional OpenAI Agents SDK lifecycle hooks for serial observation."""
from functools import lru_cache
from .integrations import observe_external_step


@lru_cache(maxsize=1)
def _hooks_class():
    from agents import RunHooks

    class Hooks(RunHooks):
        def __init__(self, run):
            super().__init__()
            self._run = run

        async def on_agent_start(self, context, agent):
            observe_external_step(self._run, "openai-agents", agent.name, completed=False)

        async def on_agent_end(self, context, agent, output):
            observe_external_step(self._run, "openai-agents", agent.name)

    return Hooks


def make_run_hooks(run):
    return _hooks_class()(run)
