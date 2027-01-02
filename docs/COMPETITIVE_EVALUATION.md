# Competitive evaluation protocol (031–032)

Initial reference: OpenAI Agents SDK, tested version 0.30.0. Official guardrails documentation: https://openai.github.io/openai-agents-python/guardrails/ . It supports tool checks and approval workflows; do not treat absent configuration as a competitor defect.

Compare equivalent configured policies using identical deterministic tool inputs, side effects, Python version, hardware and repetitions. Cases: authorized action, missing prerequisite, missing approval, revoked approval, unrelated successful call after failure, linked recovery, invalid output. Record actual side effects separately from report verdicts. For features requiring custom integration, report implementation effort and distinguish unsupported from failed. Measure median and p95 latency, peak Python allocations, and false positives/negatives. No live model or API costs in initial tests. No superiority claim until matched tests are executed. NeMo Guardrails and Agent Guard remain candidates pending source/version verification.

## Official reference review — 2027-01-02

https://openai.github.io/openai-agents-python/guardrails/
https://openai.github.io/openai-agents-python/human_in_the_loop/

Current documentation describes pre/post function-tool checks and per-call approval workflows. These capabilities must be enabled in the reference implementation. Current documentation may differ from pinned SDK 0.30.0; verify actual APIs before executing comparisons. PathProof tool-name approval is not equivalent to per-call approval. Causal recovery and authenticated evidence are candidate differentiation areas, not established exclusive features. Do not score an untested competitor as failing.

## Output-only ablation
Run https://github.com/BeboBebo007/pathproof-ai/actions/runs/53288488659 passed. Four fixtures: output-only rule misclassifies one, joint evidence rule zero. This is a deliberately restricted reference, not a competitive advantage claim. Next gate: compare equivalent recovery-aware implementations, including integration effort, not merely output-only checks.

## Recovery-aware reference parity
Run https://github.com/BeboBebo007/pathproof-ai/actions/runs/53288655421: 12 fixtures passed. Both PathProof and the custom state machine agree on all fixture decisions. No accuracy advantage demonstrated. Reference receives the same declared recovery information; neither independently verifies external recovery. Do not equate this custom reference with a vendor SDK. Commercial gate remains closed.
