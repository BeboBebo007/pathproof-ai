import base64
import pytest
from pathproof.keys import load_evidence_key


def test_external_key(monkeypatch):
    key = b"x" * 32
    monkeypatch.setenv("PATHPROOF_EVIDENCE_KEY", base64.b64encode(key).decode())
    assert load_evidence_key() == key


@pytest.mark.parametrize("value", ["", "invalid!", "c2hvcnQ="])
def test_invalid_key_fails_closed(monkeypatch, value):
    monkeypatch.setenv("PATHPROOF_EVIDENCE_KEY", value)
    with pytest.raises(ValueError) as error:
        load_evidence_key()
    if value:
        assert value not in str(error.value)


def test_missing_key(monkeypatch):
    monkeypatch.delenv("PATHPROOF_EVIDENCE_KEY", raising=False)
    with pytest.raises(ValueError):
        load_evidence_key()
