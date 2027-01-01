"""Synthetic evaluator benchmark; run in each checkout with the same Python."""
import json
import statistics
import time
import tracemalloc
from datetime import datetime, timezone
from pathproof.models import AgentEvent, AgentRun, EventType
from pathproof.evaluator import evaluate_run
from pathproof.policy import Policy


def main():
    for n in (100, 1000, 5000):
        now = datetime.now(timezone.utc)
        run = AgentRun("bench", "agent", "1", "test", now)
        for i in range(n):
            run.events.extend([
                AgentEvent(f"f{i}", "bench", EventType.TOOL_FAILED, now, 2*i+1, name="read"),
                AgentEvent(f"r{i}", "bench", EventType.TOOL_REQUESTED, now, 2*i+2, name="read"),
            ])
        times = []
        for _ in range(5):
            start = time.perf_counter()
            result = evaluate_run(run, Policy())
            times.append(time.perf_counter()-start)
        tracemalloc.start()
        result = evaluate_run(run, Policy())
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        print(json.dumps({"events": 2*n, "median_seconds": statistics.median(times),
                          "peak_evaluation_bytes": peak,
                          "F009": sum(f.code == "F009" for f in result.detected_failures)}))


if __name__ == "__main__":
    main()
