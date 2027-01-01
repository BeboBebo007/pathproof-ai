"""Offline representative support-agent workflows; no customer data or network."""
import pytest
from pathproof import AgentMonitor, Policy, EnforcementMode, OutputValidationResult
from pathproof.exceptions import PolicyViolationError
from pathproof.integrations import observe_external_step


@pytest.mark.parametrize("framework", ["openai-agents", "langgraph", "opentelemetry"])
@pytest.mark.parametrize("verified", [True, False])
def test_support_ticket_workflow(framework, verified):
    policy = Policy(
        allowed_tools={"create_ticket"},
        required_steps_before_tools={"create_ticket": {"identity_verified"}},
        approval_required_tools={"create_ticket"},
        require_output_validation=True,
        enforcement_mode=EnforcementMode.BLOCK,
    )
    calls = []
    def create_ticket():
        calls.append("ticket")
        return {"ticket_id": "DEMO-1"}

    with AgentMonitor("support", policy=policy).run("synthetic complaint") as run:
        observe_external_step(run, framework, "identity_verified")
        run.approve("create_ticket")
        if verified:
            run.record_step("identity_verified")
            result = run.tool_call(name="create_ticket", arguments={}, function=create_ticket)
            run.record_output(result, validator=lambda data: OutputValidationResult(
                success=data.get("ticket_id") == "DEMO-1"))
        else:
            with pytest.raises(PolicyViolationError):
                run.tool_call(name="create_ticket", arguments={}, function=create_ticket)
    report = run.evaluate()
    assert calls == (["ticket"] if verified else [])
    assert report.status == ("passed" if verified else "failed")
    assert report.metrics["external_steps"] == 1
