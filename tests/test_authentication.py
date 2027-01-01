import copy
import pytest
from pathproof import AgentMonitor, build_evidence_bundle
from pathproof import authenticate_evidence, verify_authenticated_evidence

KEY = b"test-only-key-not-for-production!"


def bundle():
    with AgentMonitor("auth").run("task") as run:
        run.record_output("answer", success=True)
    return build_evidence_bundle(run.run, run.evaluate()).to_dict()


def test_authenticated_roundtrip():
    b = bundle()
    e = authenticate_evidence(b, key=KEY, source_id="local")
    assert verify_authenticated_evidence(e, key=KEY, expected_source_id="local")
    assert not verify_authenticated_evidence(e, key=b"x"*32, expected_source_id="local")
    assert not verify_authenticated_evidence(e, key=KEY, expected_source_id="other")
    assert not verify_authenticated_evidence(b, key=KEY, expected_source_id="local")


@pytest.mark.parametrize("field", ["created_at", "run_id", "bundle_fingerprint"])
def test_tampering(field):
    e = authenticate_evidence(bundle(), key=KEY, source_id="local")
    e["bundle"][field] = "changed"
    assert not verify_authenticated_evidence(e, key=KEY, expected_source_id="local")


def test_snapshot_and_short_key():
    b = bundle()
    e = authenticate_evidence(b, key=KEY, source_id="local")
    b["created_at"] = "changed"
    assert verify_authenticated_evidence(e, key=KEY, expected_source_id="local")
    with pytest.raises(ValueError):
        authenticate_evidence(b, key=b"short", source_id="local")
