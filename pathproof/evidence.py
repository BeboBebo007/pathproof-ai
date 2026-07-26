from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import json
from typing import Any

from .models import AgentRun, EvaluationResult
from .normalization import to_json_safe


def _canonical_json(value: Any) -> str:
    return json.dumps(
        to_json_safe(value),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )


def sha256_digest(value: Any) -> str:
    return hashlib.sha256(_canonical_json(value).encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class EvidenceBundle:
    schema_version: str
    run_id: str
    created_at: str
    run: dict[str, Any]
    evaluation: dict[str, Any]
    run_fingerprint: str
    evaluation_fingerprint: str
    bundle_fingerprint: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": self.schema_version,
            "run_id": self.run_id,
            "created_at": self.created_at,
            "run": self.run,
            "evaluation": self.evaluation,
            "run_fingerprint": self.run_fingerprint,
            "evaluation_fingerprint": self.evaluation_fingerprint,
            "bundle_fingerprint": self.bundle_fingerprint,
        }

    def to_json(self, *, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=indent, sort_keys=True)

    def verify(self) -> bool:
        return verify_evidence_bundle(self.to_dict())


def build_evidence_bundle(run: AgentRun, evaluation: EvaluationResult) -> EvidenceBundle:
    run_data = run.to_dict()
    evaluation_data = evaluation.to_dict()
    run_fingerprint = sha256_digest(run_data)
    evaluation_fingerprint = sha256_digest(evaluation_data)
    signed_content = {
        "schema_version": "pathproof.evidence.v1",
        "run_id": run.run_id,
        "run_fingerprint": run_fingerprint,
        "evaluation_fingerprint": evaluation_fingerprint,
    }
    bundle_fingerprint = sha256_digest(signed_content)
    return EvidenceBundle(
        schema_version="pathproof.evidence.v1",
        run_id=run.run_id,
        created_at=datetime.now(timezone.utc).isoformat(),
        run=run_data,
        evaluation=evaluation_data,
        run_fingerprint=run_fingerprint,
        evaluation_fingerprint=evaluation_fingerprint,
        bundle_fingerprint=bundle_fingerprint,
    )


def verify_evidence_bundle(bundle: dict[str, Any]) -> bool:
    try:
        run_fingerprint = sha256_digest(bundle["run"])
        evaluation_fingerprint = sha256_digest(bundle["evaluation"])
        signed_content = {
            "schema_version": bundle["schema_version"],
            "run_id": bundle["run_id"],
            "run_fingerprint": run_fingerprint,
            "evaluation_fingerprint": evaluation_fingerprint,
        }
        bundle_fingerprint = sha256_digest(signed_content)
        return (
            run_fingerprint == bundle["run_fingerprint"]
            and evaluation_fingerprint == bundle["evaluation_fingerprint"]
            and bundle_fingerprint == bundle["bundle_fingerprint"]
        )
    except (KeyError, TypeError, ValueError):
        return False
