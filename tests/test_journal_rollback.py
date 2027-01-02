import pytest
from pathproof.journal import journal_checkpoint, recover_at_trusted_count


@pytest.mark.parametrize("old", [False, True])
def test_trusted_count_rejects_rollback(old):
    key = b"k" * 32
    events = [{"run_id": "r", "sequence_number": i} for i in range(1, 2 if old else 3)]
    checkpoint = journal_checkpoint(events, key=key, run_id="r")
    class Storage:
        def recover_events(self, run_id):
            return events
    if old:
        with pytest.raises(ValueError):
            recover_at_trusted_count(Storage(), "r", checkpoint=checkpoint, key=key, trusted_count=2)
    else:
        assert recover_at_trusted_count(Storage(), "r", checkpoint=checkpoint, key=key, trusted_count=2) == events
