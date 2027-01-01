"""Optional LangGraph node wrappers; no import-time dependency."""
from functools import wraps
from inspect import iscoroutinefunction
from .integrations import observe_external_step


def observe_node(run, name, node):
    """Wrap a state-only node; preserve its return value and exceptions."""
    if iscoroutinefunction(node):
        @wraps(node)
        async def async_node(state):
            observe_external_step(run, "langgraph", name, completed=False)
            result = await node(state)
            observe_external_step(run, "langgraph", name)
            return result
        return async_node

    @wraps(node)
    def sync_node(state):
        observe_external_step(run, "langgraph", name, completed=False)
        result = node(state)
        observe_external_step(run, "langgraph", name)
        return result
    return sync_node
