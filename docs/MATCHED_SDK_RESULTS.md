# Matched SDK baseline — measured results

Run: https://github.com/BeboBebo007/pathproof-ai/actions/runs/53219724884
Commit: d0466b2101b8681b98beff6e6646748b71caff77
30 timed runs per arm, alternating order, offline deterministic model.

| Arm | Median ms | P95 ms | Peak traced bytes |
|---|---:|---:|---:|
| SDK | 1.376853 | 1.436155 | 52573 |
| SDK + PathProof | 1.820999 | 1.945095 | 58968 |

Median overhead 32.26%, peak allocation overhead 12.16%. One memory sample per arm. No RSS, energy, production workloads or safety comparison. Both arms returned identical fixture output. The observation-only adapter is not a guardrail. The provisional 5% overhead target is not met on this workload. Do not claim competitive superiority.

## Cached hook class follow-up
Run https://github.com/BeboBebo007/pathproof-ai/actions/runs/53220239644 ; SDK integration run 53220239604: 4 passed.
SDK median 0.682278 ms, p95 0.760155 ms, peak 52621 bytes; observed median 0.876769 ms, p95 0.962547 ms, peak 56114 bytes. Relative overhead 28.51%, peak overhead 6.64%. Different CI runner execution; cannot attribute cross-run change causally to patch. Target remains unmet. Next comparison should use both revisions on one runner.

## Same-runner historical comparison
Run https://github.com/BeboBebo007/pathproof-ai/actions/runs/53288085518 succeeded. Previous failed checkout fixed by full history and isolated working directory. 360 timed runs across three paired rounds, plus 60 initial timed runs.

| Round | Pre-cache SDK ms | Pre-cache observed ms | Current SDK ms | Current observed ms | Pre-cache observed peak B | Current observed peak B |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 1.26305 | 1.66996 | 1.25683 | 1.634654 | 58918 | 56114 |
| 2 | 1.360184 | 1.828875 | 1.270374 | 1.653592 | 59144 | 56066 |
| 3 | 1.252811 | 1.697071 | 1.411212 | 1.856551 | 59016 | 56178 |

Relative overhead decreased in each round, but absolute observed latency increased in round 3. Fixed revision order and single runner limit causal inference. 5% target unmet. No safety superiority demonstrated.
