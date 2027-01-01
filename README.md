<div align="center">

# 🛡️ PathProof

### Evidence-driven execution-path assurance for AI agents

[![Release candidate](https://img.shields.io/badge/Preview-0.2.0rc4-D4AF37?style=for-the-badge)](https://pypi.org/project/pathproof-ai/)
[![Python](https://img.shields.io/badge/Python-3.10--3.13-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![License](https://img.shields.io/badge/License-Apache_2.0-64748B?style=for-the-badge)](LICENSE)

[![PyPI](https://img.shields.io/pypi/v/pathproof-ai?style=flat-square&color=2563EB)](https://pypi.org/project/pathproof-ai/)
[![Tests](https://github.com/BeboBebo007/pathproof-ai/actions/workflows/tests.yml/badge.svg?branch=rehabilitation)](https://github.com/BeboBebo007/pathproof-ai/actions/workflows/tests.yml)
[![Local first](https://img.shields.io/badge/Architecture-Local_first-059669?style=flat-square)](#local-first-design)

[Quick start](#quick-start) · [Capabilities](#core-capabilities) · [Policy modes](#policy-enforcement-modes) · [Demonstrator](#real-world-verified-outcomes-demonstrator)

</div>

---

> [!IMPORTANT]
> PathProof is a release candidate for evaluation and controlled testing, not a standalone production safety or compliance guarantee.

## At a glance

| 🟦 Observe | 🟨 Enforce | 🟩 Validate | 🟪 Evidence |
| :--- | :--- | :--- | :--- |
| Record agent steps and tool calls | Apply declared policies and approval gates | Check explicit outcomes and local validators | Inspect reports, fingerprints and execution graphs |

```mermaid
flowchart LR
    A["Agent execution"] --> B["PathProof monitoring"]
    B --> C["Policy checks"]
    C --> D["Recorded outcomes"]
    D --> E["Evidence & reports"]
    classDef blue fill:#1e40af,color:#fff,stroke:#60a5fa
    classDef gold fill:#854d0e,color:#fff,stroke:#fbbf24
    classDef green fill:#065f46,color:#fff,stroke:#34d399
    classDef purple fill:#5b21b6,color:#fff,stroke:#a78bfa
    class A,B blue
    class C gold
    class D green
    class E purple
```

---

> PathProof verifies the execution path of AI agents — not filesystem paths.

PathProof is a local-first Python library for monitoring agent runs, enforcing runtime policies,
detecting unsafe execution paths, and producing evidence that explains how an output was reached.

## Current status

- Current release candidate: `0.2.0rc4` — PathProof Preview 4: Verified Outcomes
- Public release candidate; suitable for evaluation, prototyping, and controlled internal testing
- Not yet recommended as the sole control layer for production-critical or regulated systems

## Development branch guide

The rehabilitation branch contains unreleased changes. Installing the published PyPI release does not install these changes.

| Guide | Purpose |
| --- | --- |
| [Installation](docs/INSTALLATION.md) | Windows and Linux |
| [Local dashboard](docs/DASHBOARD.md) | Offline HTML overview |
| [Authenticated evidence](docs/AUTHENTICATED_EVIDENCE.md) | Shared-key integrity |
| [Privacy](docs/PRIVACY.md) | Optional field redaction |
| [External SDKs](docs/EXTERNAL_SDK_ADAPTERS.md) | Observation adapters |
| [Benchmark](docs/EVALUATOR_BENCHMARK_2027-01-01.md) | Synthetic evaluator comparison |

## Why PathProof

An AI agent may produce a plausible result while taking an unsafe path to get there. PathProof checks the operational path: tool calls, prerequisites, approvals, policy limits, recovery after failures, and the causal chain behind the final output.

## Core capabilities

- Run and event recording
- Tool-call monitoring
- Policy enforcement, call limits, prerequisites, and approval gates
- Failure classification and explainable execution-path trust scoring
- Custom local output validators with explicit success, failure, and indeterminate outcomes
- Text and JSON reports
- Memory, JSON, and SQLite storage
- Evidence fingerprints and evidence bundles
- Run comparison and regression checks
- Causal evidence graphs and unsafe-path detection

Tool recovery requires an explicitly linked successful call before the final
output. An unrelated successful call does not clear a failure. See
[Tool recovery evidence](docs/TOOL_RECOVERY.md) for the API and limitations.

## Installation

```bash
pip install pathproof-ai
```

For this release candidate:

```bash
pip install pathproof-ai==0.2.0rc4
```

## Quick start

```python
from pathproof import AgentMonitor

monitor = AgentMonitor("support-agent")
run = monitor.run("Answer a customer request")
run.record_output({"answer": "Request completed"}, success=True)
run.close()
report = run.evaluate()
print(report.status, report.trust_score)
```

Expected output:

```text
passed 100
```

## Policy enforcement modes

> **Important:** `Policy` uses `EnforcementMode.OBSERVE` by default.
> Violations are recorded and evaluated, but the guarded tool call is not
> automatically blocked.

Use explicit blocking when a declared policy violation must prevent execution:

```python
from pathproof import AgentMonitor, EnforcementMode, Policy

policy = Policy(
    allowed_tools={"safe_tool"},
    enforcement_mode=EnforcementMode.BLOCK,
)

monitor = AgentMonitor("controlled-agent", policy=policy)
```

The exact public API names are:

```python
enforcement_mode=EnforcementMode.BLOCK
```

not `mode=` and not `EnforcementMode.BLOCKING`.

Current mode behavior:

| Mode | Behavior |
|---|---|
| `OBSERVE` | Records violations and continues execution. This is the default. |
| `WARN` | Records ordinary policy violations; runtime-limit breaches raise `RuntimeLimitError`. |
| `REQUIRE_APPROVAL` | Missing required approval raises `ApprovalRequiredError`; other declared violations remain recorded unless another rule stops execution. |
| `BLOCK` | Raises `PolicyViolationError` on a declared policy violation and prevents the guarded action from running. |

See [Policy Enforcement Modes](docs/POLICY_ENFORCEMENT_MODES.md) and run:

```bash
python examples/policy_enforcement_modes.py
```

## Explicit output outcomes

PathProof records outputs without guessing their semantic meaning.

Use an explicit outcome when the application knows whether the final result succeeded:

```python
run.record_output(
    {"answer": "Request completed"},
    success=True,
)
```

An explicitly unsuccessful result can be recorded with:

```python
run.record_output(
    {"ok": False, "reason": "The requested operation failed"},
    success=False,
)
```

When `success=False`:

- the task is marked as not completed;
- failure code `F011` is recorded;
- the evaluation status becomes `failed`;
- the execution-path trust score is reduced.

When `success` is omitted, PathProof preserves backward compatibility and
records the output without making a semantic judgment about its content.

When multiple outputs are recorded, the latest output is treated as the final
outcome. Earlier outputs remain part of the execution evidence.

`trust_score` measures recorded execution-path integrity and policy compliance.
It does not by itself prove that the output is factually correct.

Reports expose `output_validation` with the verdict and its source. Use
`Policy(require_output_validation=True)` to require an accepted application
validator result. See [Output assurance](docs/OUTPUT_ASSURANCE.md) for the
default behavior and limitations.

## Custom output validators

PathProof Preview 4 adds explicit, local output validators.
A validator can classify the final output as successful, unsuccessful,
or indeterminate without relying on hidden semantic guessing.

```python
from pathproof import AgentMonitor, OutputValidationResult


def validate_output(output):
    if output.get("ok") is True:
        return OutputValidationResult(
            success=True,
            code="OUTPUT_OK",
            message="The output satisfies the required conditions.",
        )

    return OutputValidationResult(
        success=False,
        code="OUTPUT_INVALID",
        message="The output does not satisfy the required conditions.",
    )


monitor = AgentMonitor("validated-agent")

with monitor.run("Produce a validated result") as run:
    run.record_output(
        {"ok": True},
        validator=validate_output,
    )

report = run.evaluate()
print(report.status, report.trust_score)
```

Validator outcomes:

- `success=True`: the validator accepts the final output.
- `success=False`: PathProof records failure code `F011`.
- `success=None`: the evaluation returns a validation warning.
- Validator exceptions or invalid return types produce failure code `F012`.
- An explicit `success=True` or `success=False` takes priority over the validator.

Validators are local, deterministic, and controlled by the application.
They do not provide automatic factual verification.

## What PathProof proves

PathProof can provide technical evidence that declared runtime policies were checked, recorded steps followed a traceable sequence, observed tool calls and outputs were captured, known failure conditions were detected, and the final output followed a recorded causal path.

## What PathProof does not prove

PathProof does not by itself prove factual correctness, ethical correctness, legal compliance, absence of hidden bias, real-world safety, legal admissibility of evidence, or cryptographic authenticity unless an external signing layer is added.

PathProof should be used as one assurance layer within a broader governance and safety system.

## Local-first design

PathProof does not require an external service by default. Run data can remain on the user's machine or inside the organization's own environment.

## Testing

The test suite runs automatically on Python 3.10, 3.11, 3.12, and 3.13.

```bash
python -m pytest -q
```

## Project links

- Source: https://github.com/BeboBebo007/pathproof-ai
- Issues: https://github.com/BeboBebo007/pathproof-ai/issues
- PyPI: https://pypi.org/project/pathproof-ai/

## License

Apache License 2.0.

## Real-world verified-outcomes demonstrator

PathProof includes a reproducible demonstrator that separates execution-path
assurance from final-output validation.

Run it from the repository root:

```bash
python examples/verified_outcomes_demonstrator.py
```

The demonstrator executes three scenarios:

1. A compliant path with a valid final output → `passed`, trust score `100`.
2. A successful-looking output produced through an unsafe path → policy failures
   `F003`, `F004`, and execution failure `F013`.
3. A compliant path with an invalid final output → failure `F011`, trust score `60`.

Each run generates a report, evidence bundle, and causal graph under
`demo_artifacts/`. Generated artifacts are intentionally ignored by Git because
run identifiers and timing metrics change between executions.

See [RC4 Real-World Demonstrator](docs/RC4_REAL_WORLD_DEMONSTRATOR.md) for the
full scenario design and interpretation.
