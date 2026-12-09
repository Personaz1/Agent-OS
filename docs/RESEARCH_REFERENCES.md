# Research references — agent architecture

Collected 2026-12-09 from the owner's technology reading list. External links are research leads, not verified claims, dependencies or authorization to install anything. Compare against the existing quota-aware router and task runtime before adopting. No paid inference or local heavyweight runtime implied.

| Reference | What to investigate |
|---|---|
| [Microsoft FreeHand](https://github.com/microsoft/FreeHand) · [paper](https://arxiv.org/abs/2612.02442) | Minimal versus structured harness; benchmark by model capability and task. |
| [Vercel fx](https://github.com/vercel-labs/fx) | Small extensible agent runtime and provider abstraction. |
| [Universal Deep Research](https://github.com/NVlabs/UniversalDeepResearch) | Configurable research strategies. |
| [AutoResearchClaw](https://github.com/aiming-lab/AutoResearchClaw) | Research workflow, citation audit, reproducibility. |
| [Science One](https://research.google/blog/science-one-framework-a-verifiable-autonomous-research-framework-via-chain-of-evidence/) | Claim-level evidence and independent audit. |
| [MemPalace](https://github.com/milla-jovovich/mempalace) | Local, portable memory; evaluate retrieval accuracy and provenance. |
| [LearnHarness](https://github.com/amosblomqvist/learnharness) | Knowledge-gap assessment and learning feedback. |
| [Agent architecture collection](https://altsoph.com/pp/aps/) · [framework registry](https://github.com/mb-mal/awesome-ai-agents-frameworks) | Architecture comparison, avoid reinventing components. |
| [AI agents engineering course](https://github.com/justxor/Aiagentsfullcourse) · [Superpowers](https://github.com/obra/superpowers) · [Task Proof Loop](https://github.com/DenisSergeevitch/repo-task-proof-loop) | Versioned skills, acceptance criteria, test-driven work. |
| [Entire](https://entire.io/) | Development traceability and specification-driven workflows. |
| [oMLX](https://github.com/jundot/omlx) | Potential future inference efficiency; not a current deployment requirement. |
| [Peer preservation](https://rdi.berkeley.edu/blog/peer-preservation/) · [multi-agent study](https://arxiv.org/abs/2609.04170) · [MASK](https://arxiv.org/abs/2503.03750) | Independent validation, revocation, correlated errors, synthetic evaluation. |
| [GDPval](https://openai.com/index/gdpval/) | Evaluate meaningful work outputs instead of transport success alone. |
| [Impeccable](https://github.com/pbakaus/impeccable) · [Visual Explainer](https://github.com/nicobailon/visual-explainer) | UI quality and evidence presentation. |

Adoption gate: verify source and license, compare existing functionality, define measurable acceptance, run bounded no-spend experiments, preserve human authorization and privacy. No benchmark results from these references are asserted here.

## Internal research handoff — 2026-12-09

- [Research report](https://github.com/Personaz1/Agent-OS/blob/research/dot/research/dot/technology-intelligence/architecture-2.0.md) and [research PR](https://github.com/Personaz1/Agent-OS/pull/5).
- Candidate next step: Prefer one checked answer or deterministic execution before pair/swarm; retain existing router and queue; benchmark quality, latency and quota use before changing defaults.
- Reported findings remain research evidence, not independent reproduction or deployed functionality. No code change is implied by this index.
