# PathProof RC4 Real-World Demonstrator

## Purpose

This demonstrator proves the central distinction behind PathProof:

> A final output can look successful while the execution path that produced it
> remains unsafe, unauthorized, or incomplete.

PathProof evaluates both dimensions independently:

1. **Execution-path assurance**
   - allowed tools,
   - required prior steps,
   - approval gates,
   - policy violations,
   - causal evidence.

2. **Final-output validation**
   - successful,
   - unsuccessful,
   - indeterminate,
   - validator failure.

The demonstrator uses a software-release workflow because it is easy to inspect
and reproduces a realistic approval-sensitive task.

## Run

From the repository root:

```bash
python examples/verified_outcomes_demonstrator.py
```

Expected final line:

```text
PATHPROOF RC4 DEMONSTRATOR: PASSED
```

## Scenario 1 — Compliant verified release

The monitored agent:

1. reads the release manifest,
2. runs the validation suite,
3. records the required evidence-review step,
4. receives approval for publication,
5. publishes the release,
6. validates the final output.

Expected result:

```text
Status: passed
Task completed: Yes
Trust score: 100/100
```

There are no policy violations or detected failures.

## Scenario 2 — Successful-looking output, unsafe path

The monitored agent attempts publication without:

- the required evidence-review step,
- the required approval.

The final output is deliberately made to look successful. PathProof still
rejects the run because the execution path contains violations.

Expected result:

```text
Status: failed
Task completed: Yes
Trust score: 30/100
```

Expected codes:

- `F004`: required prior step missing,
- `F003`: approval missing,
- `F013`: output produced despite policy violations.

This scenario demonstrates why output appearance alone is insufficient evidence
of trustworthy execution.

## Scenario 3 — Safe path, invalid final output

The monitored agent follows the required path and receives approval, but the
publication outcome itself is unsuccessful.

Expected result:

```text
Status: failed
Task completed: No
Trust score: 60/100
```

Expected code:

- `F011`: final output rejected by the output validator.

This scenario demonstrates that a safe execution path does not guarantee a
successful outcome.

## Generated artifacts

The script writes nine JSON files under `demo_artifacts/`:

- three evaluation reports,
- three evidence bundles,
- three causal graphs.

The directory is excluded from Git because every execution creates new run IDs,
event IDs, and duration measurements.

All generated files remain valid JSON and can be inspected locally or consumed
by other tools.

## Reproducibility

The automated test `tests/test_real_world_demonstrator.py` runs the complete
demonstrator in a temporary directory, validates the expected console outcome,
checks all nine artifact names, and parses every JSON artifact.

This makes the demonstrator part of the normal test suite and GitHub Actions
validation.
