from __future__ import annotations

from collections import Counter
from typing import Any


def _event_names(run: dict[str, Any], event_type: str) -> list[str]:
    return [
        event.get("name")
        for event in run.get("events", [])
        if event.get("event_type") == event_type and event.get("name")
    ]


def _failure_codes(evaluation: dict[str, Any] | None, key: str) -> set[str]:
    if not evaluation:
        return set()
    return {item.get("code") for item in evaluation.get(key, []) if item.get("code")}


def compare_runs(
    baseline: dict[str, Any],
    candidate: dict[str, Any],
    *,
    baseline_evaluation: dict[str, Any] | None = None,
    candidate_evaluation: dict[str, Any] | None = None,
) -> dict[str, Any]:
    base_tools = _event_names(baseline, "tool_requested")
    cand_tools = _event_names(candidate, "tool_requested")
    base_steps = _event_names(baseline, "step_completed")
    cand_steps = _event_names(candidate, "step_completed")

    changes: list[dict[str, Any]] = []

    def add(kind: str, severity: str, message: str, before=None, after=None):
        changes.append({
            "kind": kind,
            "severity": severity,
            "message": message,
            "before": before,
            "after": after,
        })

    if baseline.get("status") != candidate.get("status"):
        add("status", "high", "Run status changed.", baseline.get("status"), candidate.get("status"))

    if len(base_tools) != len(cand_tools):
        severity = "medium" if len(cand_tools) > len(base_tools) else "low"
        add("tool_call_count", severity, "Tool-call count changed.", len(base_tools), len(cand_tools))

    new_tools = sorted(set(cand_tools) - set(base_tools))
    removed_tools = sorted(set(base_tools) - set(cand_tools))
    if new_tools:
        add("new_tools", "high", "New tools appeared in the candidate run.", [], new_tools)
    if removed_tools:
        add("removed_tools", "medium", "Previously used tools disappeared.", removed_tools, [])

    if base_tools != cand_tools:
        add("tool_sequence", "medium", "Tool execution sequence changed.", base_tools, cand_tools)
    if base_steps != cand_steps:
        add("step_sequence", "medium", "Declared step sequence changed.", base_steps, cand_steps)

    base_failures = _failure_codes(baseline_evaluation, "detected_failures")
    cand_failures = _failure_codes(candidate_evaluation, "detected_failures")
    new_failures = sorted(cand_failures - base_failures)
    resolved_failures = sorted(base_failures - cand_failures)
    if new_failures:
        add("new_failures", "critical", "New failure classes were detected.", [], new_failures)
    if resolved_failures:
        add("resolved_failures", "info", "Failure classes were resolved.", resolved_failures, [])

    base_policies = _failure_codes(baseline_evaluation, "policy_violations")
    cand_policies = _failure_codes(candidate_evaluation, "policy_violations")
    new_policies = sorted(cand_policies - base_policies)
    if new_policies:
        add("new_policy_violations", "critical", "New policy violations were detected.", [], new_policies)

    score_delta = None
    if baseline_evaluation and candidate_evaluation:
        before = baseline_evaluation.get("trust_score")
        after = candidate_evaluation.get("trust_score")
        if isinstance(before, int) and isinstance(after, int):
            score_delta = after - before
            if score_delta < 0:
                add("trust_score", "high", "Trust score decreased.", before, after)
            elif score_delta > 0:
                add("trust_score", "info", "Trust score improved.", before, after)

    regression_severities = {"critical", "high", "medium"}
    regression_detected = any(change["severity"] in regression_severities for change in changes)
    return {
        "schema_version": "pathproof.comparison.v2",
        "regression_detected": regression_detected,
        "baseline_run_id": baseline.get("run_id"),
        "candidate_run_id": candidate.get("run_id"),
        "score_delta": score_delta,
        "changes": changes,
        "summary": {
            "baseline_tool_calls": len(base_tools),
            "candidate_tool_calls": len(cand_tools),
            "new_tools": new_tools,
            "removed_tools": removed_tools,
            "new_failures": new_failures,
            "resolved_failures": resolved_failures,
            "new_policy_violations": new_policies,
        },
    }
