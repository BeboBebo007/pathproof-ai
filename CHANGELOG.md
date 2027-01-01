# Changelog

## Unreleased

- Separate external observations from internal steps so they cannot satisfy
  tool prerequisites or trigger internal step limits after an external action.
- Count completed external observations separately in evaluation metrics.

- Fail the evaluation when the run itself failed or was blocked, even if an
  output was recorded earlier.
- Report the source and verdict of output validation. Add an opt-in policy
  requiring an accepted application validator verdict (`F015`).
- Reject non-boolean output verdicts and report empty validator exceptions as
  `F012`.

- Require unique request/result identities for evidence and recovery links.
- Add explicit `evidence_event_ids` to output recording. Output support links
  no longer follow from event order alone.

- Require an explicitly linked successful tool call to resolve a prior tool
  failure. Unrelated successes and handling notes alone no longer clear `F014`.
- Record request and failure identifiers for recovery and document the scope
  of inferred graph links. Existing workflows using implicit fallback success
  need to pass `recovery_of` to `tool_call`.

## 0.2.0rc4

- Added `OutputValidationResult` as a public validation model.
- Added custom local validators to `RunContext.record_output`.
- Added successful, unsuccessful, and indeterminate validator outcomes.
- Added failure code `F012` for validator exceptions and invalid return types.
- Preserved explicit `success` as the highest-priority verdict.
- Preserved backward compatibility when no validator is supplied.
- Added ten dedicated validator tests.
- Verified the full suite on Python 3.10, 3.11, 3.12, and 3.13.

## 0.2.0rc3

- Added an explicit `success` outcome to `RunContext.record_output`.
- Added failure code `F011` for explicitly unsuccessful final outputs.
- Defined the latest recorded output as the final outcome when multiple outputs exist.
- Preserved backward compatibility when no explicit outcome is supplied.
- Added dedicated output-outcome tests covering success, failure, recovery, and regression.
- Clarified that `trust_score` measures execution-path integrity and policy compliance.

## 0.2.0rc2

- Clarified that PathProof verifies AI-agent execution paths, not filesystem paths.
- Corrected release-status wording.
- Added explicit scope: what PathProof proves and does not prove.
- Added GitHub Actions tests for Python 3.10–3.13.
- Added contribution guidance and issue templates.
- Added the full Apache License 2.0 text and modern SPDX metadata.
- Improved installation and quick-start documentation.

## 0.2.0rc1

- First public release candidate.
