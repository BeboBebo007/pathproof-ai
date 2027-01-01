# External observation bridge

The dependency-free `pathproof.integrations.observe_external_step` helper records application-supplied step observations from OpenAI Agents SDK, LangGraph or OpenTelemetry integration code. It does not install callbacks, subscribe to traces, enforce external actions, or validate external results. The application must wire the framework lifecycle to this helper. Native framework compatibility remains to be tested. Do not pass sensitive payloads as step names.

External observations use `external_step_started` and `external_step_completed`
events. They do not satisfy `required_steps_before_tools`, consume internal
step limits, or authorize tools. Completed observations appear in the
`external_steps` report metric. Record a separate internal step only after the
application has actually verified the required condition.
