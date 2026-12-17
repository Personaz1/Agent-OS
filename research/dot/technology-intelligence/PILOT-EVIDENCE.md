# Missing evidence in the held-out comparison

Research-only companion to [the effort ledger](PILOT-EFFORT.md). Keep strict verified deliveries per assigned task and total human effort as the operational metrics. Use the evidence-compatible range to avoid mistaking better documentation for better underlying correctness. It is not a statistical confidence interval, causal estimate, or routing rule.

| Ledger label | Meaning for the frozen deliverable | Possible correctness |
|---|---|---|
| accepted | Independent evidence supports the deliverable | 1 |
| rejected | Independent evidence contradicts it | 0 |
| blocked | Confirmed stop before any deliverable | 0 |
| unverified | Possible deliverable, insufficient evidence | 0 or 1 |

Freeze task ID, target artifact and version, scoring rule and authoritative evidence before seeing results. Do not equate transport interruption or checker unavailability with confirmed failure: if a deliverable could exist, record unverified. A later rerun is a different attempt, not evidence for the original. Count any additional blind adjudication in the effort ledger. Don't apply these bounds to rejected/blocked labels whose meaning hasn't been audited.

For each matched task subtract single's upper bound from paired's lower bound, and single's lower bound from paired's upper bound. Sum these extremes on the fixed panel; they are sharp without additional cross-outcome constraints. A range spanning zero does not establish a winner for underlying correctness. In the 12-task synthetic fixture, strict deliveries are 5 against 4 in favor of paired review, but its possible advantage is **−3 to +2 tasks** (−25.0 to +16.7 percentage points). The test enumerates all 32 completions of the five unknowns. No model calls or observed model advantage.

Run from this directory: `python -m unittest -v test_pilot_evidence test_pilot_effort` (ten offline tests, including five existing effort tests).

Prior art: [Gao and Zhou, Evidence-Supported Bounds (CC BY-NC-ND 4.0)](https://arxiv.org/html/2605.10448v1) freezes evidence checks and separates unknowns. Their completed-record analysis differs from our all-assigned panel. The [pinned rescoring wrapper](https://github.com/AgentBenchAudit/evidence-bounds/blob/b01e6f41db59fdf9af2008d146454c25641ac7f6/scripts/rescore_packaged_case.py) uses Codex, and no upstream code license was established. No upstream code or data copied; no runner adopted or invoked.
