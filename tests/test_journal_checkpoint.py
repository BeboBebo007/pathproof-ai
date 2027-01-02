import pytest
from pathproof.journal import journal_checkpoint, verify_journal_checkpoint


@pytest.mark.parametrize("change", ["none", "tail", "payload", "wrong_key", "wrong_run", "count"])
def test_checkpoint(change):
    key = b"k" * 32
    events = [{"run_id": "r", "sequence_number": i, "value": i} for i in (1, 2)]
    checkpoint = journal_checkpoint(events, key=key, run_id="r")
    run_id = "r"
    if change == "tail":
        events.pop()
    elif change == "payload":
        events[0]["value"] = 99
    elif change == "wrong_key":
        key = b"x" * 32
    elif change == "wrong_run":
        run_id = "other"
    elif change == "count":
        checkpoint["count"] = 1
    assert verify_journal_checkpoint(events, checkpoint, key=key, run_id=run_id) == (change == "none")


def test_old_checkpoint_replay_is_documented_limitation():
    key = b"k" * 32
    old = [{"run_id": "r", "sequence_number": 1}]
    new = old + [{"run_id": "r", "sequence_number": 2}]
    old_checkpoint = journal_checkpoint(old, key=key, run_id="r")
    new_checkpoint = journal_checkpoint(new, key=key, run_id="r")
    assert verify_journal_checkpoint(old, old_checkpoint, key=key, run_id="r")
    assert not verify_journal_checkpoint(old, new_checkpoint, key=key, run_id="r")
