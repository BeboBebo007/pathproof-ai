"""Optional OpenTelemetry span processor for completed local spans."""
from .integrations import observe_external_step


def make_span_processor(run):
    from opentelemetry.sdk.trace import SpanProcessor

    class Processor(SpanProcessor):
        def on_start(self, span, parent_context=None):
            pass

        def on_end(self, span):
            observe_external_step(run, "opentelemetry", span.name)

        def shutdown(self):
            pass

        def force_flush(self, timeout_millis=30000):
            return True

    return Processor()
