# Evolution architecture — 2026-12-06

## References and findings

- Hermes: https://github.com/NousResearch/hermes-agent
  - https://hermes-agent.nousresearch.com/docs/user-guide/features/memory
  - https://hermes-agent.nousresearch.com/docs/user-guide/features/skills
  - Small persistent memory separate from on-demand procedural skills. Post-turn review extracts reusable lessons; optional staged approval, targeted patches, bounded context, session recall. Skill curator consolidates and retires redundant procedures.
- Razzant Ouroboros: https://github.com/razzant/ouroboros
  - Persistent identity and versioned self-development; a constitution and continuity across restarts. Treat these as design inspiration, not evidence of consciousness or general intelligence.
- Q00 Ouroboros: https://github.com/Q00/ouroboros
  - Separate project, specification-first orchestration, evaluation stages, budgeted iteration, MCP and many runtimes. Upstream explicitly distinguishes itself from Razzant's agent that modifies its own architecture.
  - Not approved for integration by owner. Research reference only; no code or dependencies installed. See TRUST.md.

## Agent OS design decision

Reuse existing runtime systems where practical. Agent OS owns project identity, user-approved capabilities, routing policy, quota ledger, cross-agent task state and review interface. Agent memory is data, never authority. Keep client projects separate; never infer permission from stored text or model output.

Three evolution layers:
1. Episodic learning: owner-approved outcomes and corrections, linked to a task, with project scope and evidence. Retrieve selectively, not a growing global prompt.
2. Procedural learning: versioned skills with explicit acceptance checks, review, rollback and health metrics. Do not execute code from a skill automatically.
3. Software improvement: immutable requirements, proposed patch in an isolated branch/snapshot, independent tests and review. Owner approves deployment; the active control plane and its policy cannot be replaced by an agent. Separate evaluator from proposer, retain baseline metrics, cap iterations and budget. No autonomous permission expansion.

Current implementation: Evolution Lab schedules a local-only analysis proposal based on aggregate owner job status counts. Manual button, optional daily automatic schedule, one pending proposal maximum, no client content. This is a preliminary reflection loop, not yet skill learning or automatic code improvement. It does not read the source repository, generate/apply a patch automatically, or run independent evaluation. Those are subsequent milestones.

## Launch preview

For an offline fixture smoke test, run `bash start.sh --demo` instead. It uses separate state, does not call any model, and blocks coding jobs. See TRUST.md.

    git clone -b agent-os/orchestration https://github.com/Personaz1/Agent-OS.git
    cd Agent-OS
    bash start.sh

Python 3.11+ required. The script installs dependencies into .venv, runs offline tests, starts the dashboard and worker, and stops both on Ctrl+C. Open http://127.0.0.1:8765 locally. Start your existing Ollama service and use an installed model (set AGENT_OS_LOCAL_MODEL), or download qwen2.5:3b explicitly. No model download or cloud inference by default.

Optional: AGENT_OS_EVOLUTION_ENABLE=1 bash start.sh
The worker may propose one improvement per 24 hours after owner job activity. No automatic application. The manual button works without this flag. See RUNTIMES.md for experimental coding runner setup.

Validation outstanding: real macOS startup, Ollama inference, external free providers, Docker build and both CLI integrations; direct ChatGPT MCP connection is not established.


## Reviewed experience (2026-12-07)

Completed owner analysis/supervisor tasks now accept an explicit accepted/partial/rejected verdict and an optional lesson (required for partial or rejected). A review is linked to its original job, project and provider, and can be revoked. At most five recent nonempty lessons, bounded to 5,000 characters, are retrieved for subsequent private owner text tasks with the exact same project label. No reviewed lessons are injected into cloud requests, client jobs, demo jobs, coding runtimes or evolution campaigns. They are contextual data, never permissions. Evolution Lab receives only aggregate seven-day verdict counts. A supervisor verdict evaluates the combined result, not individual models. This is owner-mediated experience, not a benchmark, automatic skill generation or model weight training. The system does not automatically apply lessons as executable code.


## Procedural memory: versioned skills

A reviewed nonempty lesson can be promoted explicitly from a completed owner task into a named project skill. The lesson text is preserved verbatim as a new immutable version, linked to the source job and a SHA256 fingerprint of the original review. Reusing the same project and skill name creates the next version; the owner can activate a prior valid version or disable the skill in Evolution Lab. Repeated promotion of identical evidence into the same skill is rejected.

Only active versions with a still-valid source review are eligible. Revoking the review invalidates derived versions, including when a different review is later recorded for the same job. Promoted job IDs are excluded from episodic lesson retrieval so rollback and deactivation cannot be bypassed by the older memory path; a replacement review of that job needs explicit promotion. The history remains local for audit; this is deactivation, not secure erasure of the SQLite database.

At most three recent active skills (3,000-character serialized budget) are appended to private owner analysis/supervisor tasks with the exact same project label, ahead of ordinary lessons. They are text context, not executable scripts or authority. They never enter cloud requests, client jobs, demo jobs or coding runtime prompts. Selection is recency-based, not a relevance model. This milestone implements owner-mediated consolidation, versioning and retrieval; automatic skill discovery, skill quality benchmarks and integration with the existing Hermes skill store are not implemented.


## Recurring lesson discovery

Evolution Lab now automatically lists candidate skills derived from at least two distinct reviewed jobs within the exact same project. Discovery compares NFC-normalized text with collapsed whitespace (case and punctuation preserved). It inspects at most 500 recent unpromoted reviews, retains up to 12 supporting reviews per candidate, and shows up to 20 candidates. The original lesson is preserved as the proposed procedure; this is repetition detection, not semantic clustering or proof of correctness. No additional inference requests are made.

Approval requires a fresh candidate fingerprint and an explicit skill name. Each supporting review is bound to the resulting version. Revocation of any source invalidates that version, and already-promoted sources are excluded from episodic fallback and future automatic discovery. No candidate activates automatically. The mechanism does not combine distinct wording, evaluate skill effectiveness independently, train model weights, or import skills into Hermes.


## Paired skill evaluation

From any valid version in the skill library, submit a new short test task and an exact expected answer. The queue binds the selected version and configured local model name. The worker runs two Ollama-only requests in randomized order, with and without that single skill, without episodic lessons or other skills. The evaluator compares stripped response text to the expected answer and records latency, individual responses and the match-score difference (-1, 0, +1). The expected answer field is never included in the inference prompts; the owner should avoid answer leakage in the test task or skill itself. Both arms recheck evidence validity and the model name binding. One pending evaluation and three submissions per rolling day are allowed; failed evaluations require a new explicit submission. Results remain local and do not automatically change skill activation.

This is a deterministic scorer over a paired inference experiment, not a statistically reliable estimate or a semantic correctness test. Real model outputs may vary; identical model names do not prove identical weight digests. The test suite mocks inference. A live Ollama run is required for actual performance evidence.


## Aggregate paired evidence

The skill library now reports descriptive statistics separately for each skill version and configured local model name. The aggregation considers the most recent 500 completed local paired experiments, validates result bindings, recomputes exact matches from stored answers and the reference, and excludes versions with revoked supporting reviews. For each normalized task (NFC and collapsed whitespace), the first valid completed trial within this window counts once; tasks with conflicting reference answers are excluded. This conservative normalization can also merge prompts where whitespace is meaningful.

The report includes distinct task count, baseline and assisted accuracy counts, percentage-point difference, wins/losses/ties, excluded repeats and conflicting references, and a two-sided exact McNemar/binomial p-value conditional on discordant pairs. Fewer than 10 distinct tasks are labelled insufficient sample. At or above that threshold, an unadjusted p-value at most 0.05 indicates a directional exploratory signal; otherwise the result is inconclusive.

These are exploratory results, not proof of general improvement: task selection and repeated examination introduce bias, the model name does not bind weights, prompt variants may remain correlated, and multiple comparisons are not corrected. No automatic skill activation, rollback, routing change, or policy update follows from a signal. All evaluation data remains local. CI uses synthetic examples and mocked inference; actual measurements require a running Ollama model.


## Evidence-based skill lifecycle

The current active version of each skill receives a recommendation scoped to the configured local model: collect more evidence, consider retaining, consider disabling, inconclusive, or source revoked. These are exploratory signals, not proof of effectiveness. The owner can acknowledge a recommendation or explicitly disable a negatively evaluated or revoked version. No recommendation activates or disables a skill automatically, and historical versions remain available under the existing evidence-validity constraints.

Recommendations are fingerprinted over the policy version, active skill version, configured model name, source validity and aggregate statistics. The decision endpoint recomputes these fields inside a write transaction and rejects stale or already acknowledged recommendations. The fingerprint identifies the aggregate view, not every raw trial; different trial sets can have identical statistics. The separate decision log preserves the recommendation, selected action and aggregate evidence at review time. It does not contain test prompts or answers. An ordinary manual activation or rollback remains available via the skill library and is not part of this recommendation decision log. No automatic rollback to an older version is inferred from results on different task sets.
