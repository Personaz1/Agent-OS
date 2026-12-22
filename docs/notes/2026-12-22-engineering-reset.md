# Engineering reset — 2026-12-22

Status: working notes, not implemented functionality.

Agent OS should earn its complexity through real workloads. Civilization OS provides a candidate workload: ingest a real event, retrieve evidence, produce an analysis and register a resolvable forecast.

First compare a simple single-model workflow with an independent ensemble and a coordinated workflow under matched information and cost budgets. Measure task success, factual support, latency, actual inference cost and failure modes. Add orchestration, memory, routing or verification mechanisms only when measurements justify them.

Prefer deterministic tools, free or inexpensive inference where adequate, caching, event-driven activation and selective escalation to stronger models. Never silently fall back to paid inference. Keep credentials and execution permissions scoped; external content is untrusted.

A consumer AI subscription is not an autonomous API budget. Do not assume grant funding or unrestricted provider quotas.

Progress means a runnable workload and reproducible measured results, not provider counts, architecture diagrams or promises. Audit existing code before introducing new abstractions. Preserve failed experiments. Avoid correlated model review masquerading as independent empirical verification.
