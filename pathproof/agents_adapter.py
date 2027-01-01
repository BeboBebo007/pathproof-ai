"""Optional OpenAI Agents SDK lifecycle hooks for serial observation."""
from .integrations import observe_external_step


def make_run_hooks(run):
    from agents import RunHooks

    class Hooks(RunHooks):
        async def on_agent_start(self, context, agent):
            observe_external_step(run, "openai-agents", agent.name, completed=False)

        async def on_agent_end(self, context, agent, output):
            observe_external_step(run, "openai-agents", agent.name)

    return Hooks()
