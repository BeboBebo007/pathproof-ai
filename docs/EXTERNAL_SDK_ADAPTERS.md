# Optional SDK adapters

Use make_run_hooks(run) from pathproof.agents_adapter as the hooks argument to an Agents SDK runner. Use make_span_processor(run) from pathproof.otel_adapter with a dedicated local TracerProvider. Both record observation only, not verified outcomes or authorization. Use serial execution and keep the PathProof run open until callbacks finish. Do not put secrets in agent or span names. The OpenTelemetry adapter records ended spans regardless of status; completion means observation, not success. No exporter is installed by the adapter. Tests use actual SDK classes and local spans; Agents hooks are tested directly and through the actual Runner using a deterministic offline model fixture. No API credentials are required.

## Verified compatibility

Python 3.12: LangGraph 1.3.6, OpenAI Agents 0.30.0, OpenTelemetry SDK 1.46.2. These are tested versions, not a guarantee of compatibility with other releases. See GitHub Actions runs 53214614940 and 53215927635.
