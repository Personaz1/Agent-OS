# Measure hands-on verification, not just free calls

Add this reporting contract to the [paired pilot](architecture-2.0.md), after
the [grader preflight](DOCUMENT-GRADER.md). It neither launches models nor
changes the routing decision. Keep the same pre-registered task IDs and
quality floor across arms. Blind the judge to arm assignment and randomize
order; use independent reviewers or counterbalance reuse where feasible.

The ledger includes every assigned task, even when nothing usable was
submitted. Count each attempted inference (including timeouts, retry, and
review) and total hands-on inspection, checking and rework in seconds from
all human verifiers, including time on rejected/blocked artifacts. Do not
count unattended waiting as hands-on; retain end-to-end delay separately.
Keep one-time checker setup out of per-run totals and report it separately.
For observed work distinguish minutes spent by the owner from other
reviewers if the roles differ; this fixture makes no claim about either.

| Synthetic arm | Strict accepted / assigned | Attempts | Accepted / 100 attempts | Hands-on total | Hands-on seconds / accepted |
| --- | ---: | ---: | ---: | ---: | ---: |
| Single | 30/40 | 44 | 68.18 | 15 min | 30.00 |
| Paired | 36/40 | 64 | 56.25 | 5 min | 8.33 |

This deliberately generated counterexample reverses the ranking depending
on what is scarce; it is not measured Agent OS performance, an owner effort
estimate, or a recommendation to default to paired review. A zero denominator
yields null; incomplete timing also yields null for time efficiency, with
coverage and known subtotals retained. Never infer that unknown time was zero.
Unverified rows aren't counted as accepted or described as judged failures.

For real results, compare held-out paired outcomes by task family, assess
critical errors separately, and agree to the time/call trade-off before
examining the ranking. A genuine held-out arm comparison is still pending.
Reproduce this example with `python pilot_effort.py`; test with
`python -m unittest -q test_pilot_effort`.
