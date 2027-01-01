"""Adversarial checks for evidence authentication and policy enforcement."""
import copy
import pytest
from pathproof import (AgentMonitor, Policy, EnforcementMode, authenticate_evidence,
                       verify_authenticated_evidence, build_evidence_bundle)
from pathproof.evidence import sha256_digest, verify_evidence_bundle
from pathproof.exceptions import PolicyViolationError

KEY = b"x" * 32


def test_recomputed_fingerprints_do_not_authenticate_forgery():
    with AgentMonitor("audit").run("task") as run:
        run.record_output("original", success=True)
    bundle = build_evidence_bundle(run.run, run.evaluate()).to_dict()
    envelope = authenticate_evidence(bundle, key=KEY, source_id="trusted")
    forged = copy.deepcopy(envelope)
    b = forged["bundle"]
    b["run"]["task"] = "forged"
    b["run_fingerprint"] = sha256_digest(b["run"])
    b["bundle_fingerprint"] = sha256_digest({
        k: b[k] for k in ("schema_version", "run_id", "run_fingerprint", "evaluation_fingerprint")
    })
    assert verify_evidence_bundle(b)
    assert not verify_authenticated_evidence(forged, key=KEY, expected_source_id="trusted")


@pytest.mark.parametrize("field,value", [
    ("algorithm", "none"), ("source_id", "attacker"), ("tag", ""), ("tag", None),
])
def test_envelope_mutations_rejected(field, value):
    with AgentMonitor("audit").run("task") as run:
        run.record_output("answer")
    envelope = authenticate_evidence(run.evidence().to_dict(), key=KEY, source_id="trusted")
    envelope[field] = value
    assert not verify_authenticated_evidence(envelope, key=KEY, expected_source_id="trusted")


def test_forbidden_tool_not_executed_after_approval():
    policy = Policy(forbidden_tools={"write"}, approval_required_tools={"write"},
                    enforcement_mode=EnforcementMode.BLOCK)
    calls = []
    with AgentMonitor("audit", policy=policy).run("task") as run:
        run.approve("write")
        with pytest.raises(PolicyViolationError):
            run.tool_call(name="write", arguments={}, function=lambda: calls.append(1))
    assert calls == []
    assert run.evaluate().status == "failed"
