"""Optional shared-key authentication for evidence bundles."""
import hashlib
import hmac
import json

from .evidence import verify_evidence_bundle


def _payload(bundle, source_id):
    return json.dumps(
        {"domain": "pathproof.evidence.hmac.v1", "source_id": source_id,
         "bundle": bundle}, sort_keys=True, separators=(",", ":"),
        ensure_ascii=False, allow_nan=False,
    ).encode("utf-8")


def authenticate_evidence(bundle: dict, *, key: bytes, source_id: str) -> dict:
    """Authenticate a JSON evidence bundle using an externally provisioned key."""
    if type(key) is not bytes or len(key) < 32:
        raise ValueError("Authentication requires a key of at least 32 bytes.")
    if type(source_id) is not str or not source_id:
        raise ValueError("A source identifier is required.")
    if not verify_evidence_bundle(bundle):
        raise ValueError("Invalid evidence fingerprints.")
    if (bundle["schema_version"] != "pathproof.evidence.v1"
            or bundle["run"]["run_id"] != bundle["run_id"]
            or bundle["evaluation"]["run_id"] != bundle["run_id"]):
        raise ValueError("Inconsistent evidence identity.")
    payload = _payload(bundle, source_id)
    return {"algorithm": "HMAC-SHA256", "source_id": source_id,
            "bundle": json.loads(payload)["bundle"],
            "tag": hmac.new(key, payload, hashlib.sha256).hexdigest()}


def verify_authenticated_evidence(envelope: dict, *, key: bytes,
                                  expected_source_id: str) -> bool:
    """Verify against a trusted external key and expected source, never envelope keys."""
    try:
        if set(envelope) != {"algorithm", "source_id", "bundle", "tag"}:
            return False
        if envelope["algorithm"] != "HMAC-SHA256" or envelope["source_id"] != expected_source_id:
            return False
        expected = authenticate_evidence(envelope["bundle"], key=key,
                                         source_id=expected_source_id)
        return hmac.compare_digest(expected["tag"], envelope["tag"])
    except (KeyError, TypeError, ValueError, OverflowError, RecursionError):
        return False
