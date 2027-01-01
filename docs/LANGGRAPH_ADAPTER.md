# LangGraph node observation

Use `observe_node(run, name, node)` when registering a state-only synchronous or asynchronous node in a graph. It records start and successful return, preserves the returned state update, and propagates exceptions. A completed step is not a validated outcome. Use only serial execution with a shared RunContext; concurrent graph branches are not supported. Nodes requiring config/runtime injection are not supported by this wrapper. Actual LangGraph package compatibility has not yet been verified.
