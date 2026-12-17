# Qualify the document checker before spending another call

The synthetic task requests an unordered list of exactly two unique records
with `id`, integer `amount_m3`, and the matching `source_id`. JSON field order
and row order are not part of this contract. The two source identifiers are
fixture labels, not evidence that a real document was read.

[VerifierBench v2, sections 3.4 and 4](https://arxiv.org/html/2610.28679v2)
motivates checking permitted alternatives before using a verifier. Its
[Apache-2.0 code](https://github.com/DwanZhang-AI/verifier-suite) and datasets
were not incorporated. The fixture and implementation here are synthetic
and do not measure a defect or performance in Agent OS, Lean or any model.

| Checker | Valid outputs accepted | Invalid outputs rejected |
| --- | ---: | ---: |
| Exact serialized equality | 1/2 | 5/5 |
| Typed comparison by row and source | 2/2 | 5/5 |

The second valid answer changes only row/field order. Invalid cases include
plausible totals with wrong rows and correct values attributed to a wrong
source. Separate unit tests exercise parse errors and grader errors, which
must not be treated as evaluated failures.

Run `python document_grader_preflight.py` and
`python -m unittest -q test_document_grader_preflight` from this directory.
Before the [paired architecture pilot](architecture-2.0.md), pin the actual
task contract, verified source excerpt, expected rows and grader version;
then try legal variants and independent negative controls. If either family
fails, keep the relevant benchmark scores unverified and fix the checker
before comparing single/review/swarm. Do not spend another model call or
start a swarm solely on a checker error. Passing this synthetic preflight
is not sufficient to validate a real extraction or provenance. No automatic
escalation, external calls or changes to the earlier paired numeric scorer.
