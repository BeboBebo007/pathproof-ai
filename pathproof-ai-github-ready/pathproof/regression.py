from __future__ import annotations

from dataclasses import dataclass, field
import json
from pathlib import Path
from typing import Any

from .models import EvaluationResult


@dataclass(frozen=True)
class RegressionCase:
    case_id: str
    name: str
    source_run_id: str
    expected_task_completed: bool
    minimum_trust_score: int
    forbidden_failure_codes: tuple[str, ...] = field(default_factory=tuple)
    forbidden_policy_codes: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": "pathproof.regression.v1",
            "case_id": self.case_id,
            "name": self.name,
            "source_run_id": self.source_run_id,
            "expected_task_completed": self.expected_task_completed,
            "minimum_trust_score": self.minimum_trust_score,
            "forbidden_failure_codes": list(self.forbidden_failure_codes),
            "forbidden_policy_codes": list(self.forbidden_policy_codes),
        }

    def save(self, path: str | Path) -> Path:
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
        return target

    @classmethod
    def load(cls, path: str | Path) -> "RegressionCase":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls(
            case_id=data["case_id"],
            name=data["name"],
            source_run_id=data["source_run_id"],
            expected_task_completed=data["expected_task_completed"],
            minimum_trust_score=data["minimum_trust_score"],
            forbidden_failure_codes=tuple(data.get("forbidden_failure_codes", [])),
            forbidden_policy_codes=tuple(data.get("forbidden_policy_codes", [])),
        )


@dataclass(frozen=True)
class RegressionResult:
    passed: bool
    reasons: tuple[str, ...]


def create_regression_case(
    result: EvaluationResult,
    *,
    name: str,
    case_id: str | None = None,
    minimum_trust_score: int | None = None,
) -> RegressionCase:
    safe_id = case_id or f"reg_{result.run_id}"
    # Failures observed in the source run become forbidden in later candidates.
    return RegressionCase(
        case_id=safe_id,
        name=name,
        source_run_id=result.run_id,
        expected_task_completed=True,
        minimum_trust_score=(
            minimum_trust_score
            if minimum_trust_score is not None
            else max(0, result.trust_score)
        ),
        forbidden_failure_codes=tuple(sorted({x.code for x in result.detected_failures})),
        forbidden_policy_codes=tuple(sorted({x.code for x in result.policy_violations})),
    )


def check_regression(case: RegressionCase, candidate: EvaluationResult) -> RegressionResult:
    reasons: list[str] = []
    if case.expected_task_completed and not candidate.task_completed:
        reasons.append("Task is no longer completed.")
    if candidate.trust_score < case.minimum_trust_score:
        reasons.append(
            f"Trust score decreased below threshold: {candidate.trust_score} < {case.minimum_trust_score}."
        )

    candidate_failures = {x.code for x in candidate.detected_failures}
    candidate_policies = {x.code for x in candidate.policy_violations}
    repeated_failures = sorted(candidate_failures.intersection(case.forbidden_failure_codes))
    repeated_policies = sorted(candidate_policies.intersection(case.forbidden_policy_codes))
    if repeated_failures:
        reasons.append(f"Forbidden failure codes remain: {', '.join(repeated_failures)}.")
    if repeated_policies:
        reasons.append(f"Forbidden policy codes remain: {', '.join(repeated_policies)}.")

    return RegressionResult(passed=not reasons, reasons=tuple(reasons))
