from pathproof import AgentMonitor, OutputValidationResult


def test_redaction_preserves_tool_arguments_and_hides_structured_secrets():
    with AgentMonitor("test", redact_sensitive=True).run("task", metadata={"password": "demo-secret"}) as run:
        result = run.tool_call(name="test", arguments={"api_key": "demo-secret"},
                               function=lambda api_key: {"nested": [{"Authorization": api_key}]})
        assert result["nested"][0]["Authorization"] == "demo-secret"
        run.record_output(result, validator=lambda data: OutputValidationResult(True))
    assert "demo-secret" not in run.evidence().to_json()
    assert "[REDACTED]" in run.evidence().to_json()


def test_redaction_hides_exception_text():
    with AgentMonitor("test", redact_sensitive=True).run("task") as run:
        run.record_error("demo-secret")
        def fail(_):
            raise ValueError("demo-secret")
        run.record_output("answer", validator=fail)
    assert "demo-secret" not in run.evidence().to_json()
