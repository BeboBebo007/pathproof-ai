# Tool recovery evidence

An unrelated successful tool call cannot establish recovery from an earlier
failure. To record recovery, pass the failed event ID as `recovery_of` when
calling the recovery tool. The referenced failure must be unresolved and
belong to the same run. A failed recovery attempt can be retried by referring
to that attempt's failure ID.

```python
from pathproof import AgentMonitor


def unavailable():
    raise RuntimeError("primary service unavailable")


with AgentMonitor("support").run("Find an answer") as run:
    run.tool_call(name="primary", arguments={}, function=unavailable)
    handled = run.handle_tool_failure("primary", note="Trying the backup")
    answer = run.tool_call(
        name="backup", arguments={}, function=lambda: {"answer": "found"},
        recovery_of=handled.metadata["failure_event_id"],
    )
    run.record_output(answer)

report = run.evaluate()
assert not any(item.code == "F014" for item in report.detected_failures)
```

`handle_tool_failure` records acknowledgment. When several unresolved failures
share a name, pass `failure_event_id` to select one. A `recovery_of` request
also counts as acknowledgment for `F009`. A handling note without a linked
successful call leaves `F014` in the report if an output follows the failure.
Recovery after an output cannot retroactively support that output.

The link records the application's declaration and a successful tool return.
It does not establish that the tool repaired the underlying problem or that
the output is correct. Graph links marked `temporal_heuristic` describe
ordering-based inferences. Use application-specific output validation and
independent controls where needed. Existing event logs without explicit
recovery links are treated conservatively.
