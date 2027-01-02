# Authenticated journal recovery

Optional API in pathproof.journal: journal_checkpoint and recover_verified_events. Supports JSON and SQLite. A checkpoint authenticates the exact ordered event prefix using HMAC-SHA256 and an external key of at least 32 bytes. Retain the latest checkpoint in a separate trusted store; do not trust a checkpoint recovered alongside untrusted events. A missing tail relative to that checkpoint is rejected. Events written after the checkpoint are not authenticated by it. An old valid checkpoint and matching old prefix can still be replayed. No automatic checkpoint persistence, freshness, completion, external semantic truth or independent security audit is claimed.

Example (caller manages key and trusted checkpoint persistence):

```python
from pathproof.journal import journal_checkpoint, recover_verified_events
# storage, run_id, key supplied by application
checkpoint = journal_checkpoint(storage.recover_events(run_id), key=key, run_id=run_id)
# Persist checkpoint separately in a trusted store before relying on it.
events = recover_verified_events(storage, run_id, checkpoint=checkpoint, key=key)
```

Checkpoint tests: https://github.com/BeboBebo007/pathproof-ai/actions/runs/53289145750
