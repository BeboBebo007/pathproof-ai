# Matched SDK baseline — measured results

Run: https://github.com/BeboBebo007/pathproof-ai/actions/runs/53219724884
Commit: d0466b2101b8681b98beff6e6646748b71caff77
30 timed runs per arm, alternating order, offline deterministic model.

| Arm | Median ms | P95 ms | Peak traced bytes |
|---|---:|---:|---:|
| SDK | 1.376853 | 1.436155 | 52573 |
| SDK + PathProof | 1.820999 | 1.945095 | 58968 |

Median overhead 32.26%, peak allocation overhead 12.16%. One memory sample per arm. No RSS, energy, production workloads or safety comparison. Both arms returned identical fixture output. The observation-only adapter is not a guardrail. The provisional 5% overhead target is not met on this workload. Do not claim competitive superiority.
