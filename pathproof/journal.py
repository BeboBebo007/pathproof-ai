"""Authenticate a persisted journal prefix against an externally retained checkpoint."""
import hashlib
import hmac
import json


def journal_checkpoint(events, *, key: bytes, run_id: str) -> dict:
    if type(key) is not bytes or len(key) < 32:
        raise ValueError("A key of at least 32 bytes is required.")
    if type(run_id) is not str or not run_id:
        raise ValueError("Invalid run identifier.")
    if type(events) is not list:
        raise ValueError("Expected event list.")
    for i, event in enumerate(events, 1):
        if (event["run_id"] != run_id or type(event["sequence_number"]) is not int
                or event["sequence_number"] != i):
            raise ValueError("Invalid journal sequence.")
    payload = json.dumps({"domain": "pathproof.journal.v1", "run_id": run_id,
                          "events": events}, sort_keys=True, separators=(",", ":"),
                         ensure_ascii=False, allow_nan=False).encode("utf-8")
    return {"count": len(events), "tag": hmac.new(key, payload, hashlib.sha256).hexdigest()}


def verify_journal_checkpoint(events, checkpoint, *, key: bytes, run_id: str) -> bool:
    try:
        expected = journal_checkpoint(events, key=key, run_id=run_id)
        return (set(checkpoint) == {"count", "tag"}
                and type(checkpoint["count"]) is int
                and checkpoint["count"] == expected["count"]
                and hmac.compare_digest(checkpoint["tag"], expected["tag"]))
    except (ValueError, TypeError, KeyError, OverflowError, RecursionError):
        return False


def recover_verified_events(storage, run_id: str, *, checkpoint: dict, key: bytes) -> list[dict]:
    """Recover only a prefix matching a trusted externally retained checkpoint.

    The caller must supply the latest trusted checkpoint; freshness and
    completion are not inferred from authentication.
    """
    events = storage.recover_events(run_id)
    if not verify_journal_checkpoint(events, checkpoint, key=key, run_id=run_id):
        raise ValueError("Journal checkpoint verification failed.")
    return events


def recover_at_trusted_count(storage, run_id: str, *, checkpoint: dict,
                             key: bytes, trusted_count: int) -> list[dict]:
    """Reject rollback below an independently trusted exact event count.

    The caller must protect and update trusted_count outside the journal.
    Equal-count forks and rollback of that external state are not prevented.
    """
    if type(trusted_count) is not int or trusted_count < 0:
        raise ValueError("Invalid trusted event count.")
    events = recover_verified_events(storage, run_id, checkpoint=checkpoint, key=key)
    if len(events) != trusted_count:
        raise ValueError("Journal does not match trusted event count.")
    return events
