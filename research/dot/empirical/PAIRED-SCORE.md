# Zero-call acceptance pair

Use the existing synthetic Empirical Record fixture. The structural validator
correctly accepts its shape even if the submitted verdict is not arithmetically
justified. Leave that validator and the schema unchanged.

| Prediction | Baseline | Observation | Candidate error | Baseline error | Computed |
|---:|---:|---:|---:|---:|---|
| 10 | 8 | 11 | 1 | 3 | supported |
| 10 | 8 | 4 | 6 | 4 | not_supported |

Only the observation value changes; both records still declare `supported`.
The scorer returns a conflict for the second, retaining the original record.
It handles one factual observation and a strict rule; a tie does not win.
Select `paired_abs_error_strict_v1` from trusted configuration pinned to an
experiment and code revision, not from model output. Unrecognized or
inapplicable policies remain unverified. It checks consistency, not genuine
provenance, preregistration, or verifier independence. If those properties
are needed, verify them separately before giving evidence any weight.

Run `python -m unittest -q` in this directory with the existing test dependency.
No model calls, no extra harness, and no integration with runtime or memory
promotion. The result is a synthetic regression check, not a model benchmark.
