# Evaluator benchmark — 2027-01-01

Original: baaace79ebb744cce330a727814f391b66c158d8
Candidate: 7a98d543351d82b9c771ce01e4535374be7d9808
Runner: Ubuntu 26.04, CPython 3.12.16.
Run: https://github.com/BeboBebo007/pathproof-ai/actions/runs/53209722361

| Events | Original median seconds | Candidate median seconds | Original peak bytes | Candidate peak bytes | F009 both |
|---:|---:|---:|---:|---:|---:|
| 200 | 0.005743100 | 0.000575276 | 39785 | 35153 | 100 |
| 2000 | 0.507465473 | 0.005316404 | 381106 | 332778 | 1000 |
| 10000 | 12.360626038 | 0.027049959 | 1889922 | 1648994 | 5000 |

Five timing repetitions per size per version. Peak Python allocations measured separately with tracemalloc; input construction excluded. Synthetic alternating failure/request workload. Equal F009 counts do not establish full report equivalence. No competitor, production, energy or RSS comparison. Results are one CI run, not independent replication.
