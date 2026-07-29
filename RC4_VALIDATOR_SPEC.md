\# PathProof Preview 4 — Output Validator Specification



Technical target: 0.2.0rc4



\## 1. Purpose



PathProof Preview 4 introduces custom output validators.



A validator allows an application to evaluate the semantic success of a

recorded output without requiring the caller to always pass `success=True`

or `success=False` manually.



\## 2. Existing behavior



The following behavior from 0.2.0rc3 must remain supported:



```python

run.record\_output(output)

run.record\_output(output, success=True)

run.record\_output(output, success=False)

