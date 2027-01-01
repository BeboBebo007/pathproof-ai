# Output assurance

An evaluation reports execution completion, policy and path findings, and the
output verdict separately. `task_completed` describes the recorded outcome
under the selected policy. It can be true while `status` is `failed` because
the path violated a rule. A failed or blocked run always has a failed status.

The `output_validation` object reports a `source` of `none`, `caller`, or
`validator` and a `verdict` of `missing`, `unverified`, `accepted`, `rejected`,
`indeterminate`, or `error`. An explicit `success` value takes precedence over
the validator. A validator must return `OutputValidationResult` with a boolean
or `None` success value. Exceptions and invalid verdicts produce `F012`.

By default, an output without a verdict can still pass the execution checks.
Applications that need a validator to accept the final output can opt in:

```python
from pathproof import AgentMonitor, OutputValidationResult, Policy

def validate(output):
    return OutputValidationResult(success=output.get("confirmed") is True)

monitor = AgentMonitor("support", policy=Policy(require_output_validation=True))
with monitor.run("Check a request") as run:
    run.record_output({"confirmed": True}, validator=validate)
report = run.evaluate()
assert report.status == "passed"
assert report.output_validation == {"source": "validator", "verdict": "accepted"}
```

In this mode, an absent, caller-only, or indeterminate verdict produces `F015`.
Rejected and broken validators already produce `F011` and `F012` respectively.
The application supplies the validator. Its acceptance does not establish
independent factual correctness or authenticate the recorded evidence.
