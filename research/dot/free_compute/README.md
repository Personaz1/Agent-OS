# Free Compute Infrastructure

Research only, 2026-12-07 UTC. No core router/runner edits, accounts, secrets, payments, paid APIs, live runners or servers. No Codex, Work, Hermes or Ollama execution. Everything in this directory defaults to detection/reporting, never auto-activation.

## 1. Inference: count verified routes, not model names

[25-route ledger](routes.json) · [live evidence](live-evidence.json) · [prior registry](../registry.json). Four routes have direct Dot evidence across iterations (Kilo, Pollinations Classic, OVHcloud, AI Horde); Groq and Gemini have separate owner-reported confirmations. That is **six routes with positive evidence of different strengths**, not ten independently live-verified providers or six additive capacity pools. OpenRouter inference remains owner-reported 429; Cloudflare is adapter-ready without observed inference. Extra recurring/account-gated candidates include Z.AI, ModelScope, Synap, IBM and Vercel. No request or account signup was performed on them. LLM7's public catalog was HTTP 200, but recent official terms require tokens and describe paid usage; do not rely on outdated anonymous lists. Trials and user-pays services do not qualify.

- **OVHcloud / Olala-v1.0-mini-7A1B:** anonymous exact constrained-text response (2.940 s to full reply, no Authorization, zero-price catalog). Tool probe returned 429 before any usable tool call; raw `Retry-After=2076456` recorded. No retry; this is a single response, not a verified quota/reset policy. Treat it as at least a hold for that observed route, not a throughput estimate.
- **AI Horde / koboldcpp/gemma-4-E4B-it:** anonymous exact text in 15.486 s. Community volunteer pool, no availability contract. One short probe proves neither tool calling nor latency/reliability distribution. Keep requests synthetic/public on unreviewed routes even if they're free.
- **Evidence by model:** [Kilo/Pollinations tool round-trips](../tool-roundtrip.json) have actual two-turn timings; [Kilo cap samples](../mini-bench.json) have observed median and reasoning tokens; the [new evidence](live-evidence.json) retains individual full-response timings; [observed-speed.json](observed-speed.json) joins on provider + model ID. Do not copy latency across models, provider pools or request profiles. No concurrency stress test was performed.

## 2. OpenRouter and Kilo: catalog ≠ free capacity

[Machine capability matrix](model-matrix.json): Kilo 9 pinned free candidates + 2 aliases, OpenRouter 11 pinned candidates + 1 alias in the captured catalog. This is not a list of independent compute providers. Both catalogs expose the same Nvidia Lightning and Liquid model IDs, and route metadata points to the same named upstreams. OpenRouter also routes the inspected Gemma through Google AI Studio. Aliases select a dynamic child and cannot receive a pinned model's capability or privacy score. Catalog requests succeeded for all three inspected OpenRouter endpoint lists; that does not contradict a generation 429. Capability labels distinguish catalog advertisement and docs, rather than promising actual generation. Max context, an advertised maximum completion, live feature compatibility, and transport-level parallelism are separate; an unknown field is not zero or false. A feature absent from a catalog is only `not_listed`. Per-request parallel tool calls are not HTTP concurrent request capacity. Remote `last_30m` indicators (if present) are vendor statistics, not ours.

| Symptom | Evidence required | Safe handling |
|---|---|---|
| OpenRouter account free quota | Platform rate-limit headers or `data.free_model_daily_requests.{limit,used,remaining}` from read-only authenticated `GET /api/v1/key` | Day cap by account, UTC day. The USD budget fields and the remaining minute allowance are different; do not infer RPM remaining from the daily object. We didn't authenticate. |
| Upstream shared pool 429 | `provider_code` or upstream `limit_source` when supplied, route tag and timestamp | Cool only affected shared scope when known. Kilo and OpenRouter aliases pointing at that scope are not independent fallbacks. |
| Naked 429 | No trusted scope evidence | Record scope unknown, stop or defer conservatively. Never diagnose the owner's 429 from HTTP alone. |
| HTTP 200 with `length`, streamed error, or non-validated output | Terminal reason, JSON/schema check, token/latency metrics | Record transport and task outcome separately. A short prompt can exhaust completion tokens in reasoning; the existing 768-token Kilo case did. |
| Context exceeded / 400 | Actual provider error and request profile | Recalculate prompt+output+headroom against endpoint context, plus separate input/output bounds. Don't retry unchanged. |

Official references: [OpenRouter limits](https://openrouter.ai/docs/api_reference/limits), [error headers](https://openrouter.ai/docs/api_reference/errors-and-debugging), [route controls](https://openrouter.ai/docs/guides/routing/provider-selection), [model endpoint limits](https://openrouter.ai/docs/api/api-reference/endpoints/list-all-endpoints-for-a-model), [Kilo limits and billing](https://kilo.ai/docs/gateway/usage-and-billing#free-model-rate-limits), [Kilo request contract](https://kilo.ai/docs/gateway/api-reference), [Retry-After](https://www.rfc-editor.org/rfc/rfc9110.html#name-retry-after).

## 3. Zero-budget daily throughput

Optimize **validated useful work**, not HTTP success or requests consumed. Each job class has a weight, deadline, and conservative per-attempt request, input/output-token, and slot-second budget. Assign a job to an eligible route only if it fits **all** shared quota scopes (account, egress IP, model, provider) and fits actual payload/security rules. Reserve budgets before submit; an ambiguous timeout does not refund a possibly accepted request. No account/IP/key rotation, hidden paid paths, enrollment or quota evasion.

For one fixed task class use the upper bound `min(floor(remaining_scope_budget / reserved_per_job_scope))` across scopes, including time; this is not available capacity. Example: the 50 no-purchase OpenRouter calls/day give at most 25 two-call tasks before RPM, upstream failures or health hold. Pollinations' 100/day gives at most 50 such tasks before 45-second pacing. Kilo's 200/hour applies to the shared egress IP, not each model, and actual upstream availability can be lower. Do not sum unknown or shared pools. Move exact/deterministic operations to bounded local functions; use a constrained smaller model for straightforward text, preserve room for reasoning and keep a small error budget. Lower-rank fallback if timeout or model deadline makes success unlikely. First observed success is not a stable probability; collect spaced observations by route/model/task class, use a conservative lower confidence bound (or cold-start unknown), and rank by quality-adjusted completed work per bottleneck resource.

[Quota primitives](quota_policy.py) are isolated research helpers, not runtime. Honor the later of a valid Retry-After, provider reset and local quota eligibility, then add nonnegative jitter. No signal is not permission to retry; establish a bounded defer/hold policy. Admit strictly free explicit routes only; for OpenRouter require exact vetted model and provider tag, fresh zero-rate metadata, required parameters, no paid plugins/BYOK/automatic fallbacks, and zero price caps where supported, verified against actual request features and billing. Do not pass incomplete or duplicate tool effects into retries.

## 4. Remote execution

[Six environment contracts](remote-executors.json). **Codespaces** is a useful time-boxed development/review runner within owner entitlement (120 core-hours = at most 60 hours on 2 vCPU); **Cloudflare Workers Free** is a lightweight bounded HTTP coordinator, not a full agent sandbox. **Modal** is the closest general Sandbox candidate with monthly credits but only eligible after separately verifying a hard zero-spend guard; cardless/zero overage is not assumed. E2B and Daytona offers checked are one-time, and Actions is for related repo CI only. No account/runner is currently activated by this work. For a benign job handoff, pin artifact hash/image, workspace scope, read-only inputs, CPU/RAM/time/cancel, outbound allowlist or no network, require explicit approval for external side effects, attest the result and destroy the ephemeral environment. Paying for inference is independent from host allowance.

## 5. Reproduce / watch drift

From `research/dot` with standard Python:

```sh
python -m unittest -q
python -m free_compute.model_matrix > current.json
python -m free_compute.model_matrix --baseline free_compute/model-matrix.json --current current.json
# Optional, explicitly requested and only after checking route terms/hold:
python -m free_compute.public_probe --anonymous ai_horde
python -m free_compute.public_probe --anonymous ovhcloud
python -m free_compute.tool_probe --live
```

The last commands issue real anonymous model requests, can consume free capacity and should not be part of CI. Do **not** rerun OVHcloud while the observed hold remains unresolved. Run the GET-only comparison on a restrained cadence; structural hashes ignore timing, while endpoint diffs ignore rolling vendor speed samples. Missing/expensive models, context/capability changes, alias/pool drift and malformed catalogs create review/hold signals, never enable a new route. A transient empty/bad catalog is not proof of delisting; confirm changes and check official pricing/release notes (catalogs alone cannot detect quota or contract changes). Keep an app-independent baseline, conditional validators where documented, a review record and a freshness deadline; poll once per week unless a material outage warrants an authorized one-off. Only consider bounded optional live probes after eligibility review; publish sanitized statuses/latencies, never credentials, raw prompts or outputs.

## 6. Follow-up: repeat results and next genuine free tiers

[Second observation](followup-evidence.json): Kilo/Liquid returned exact PONG (9.923 s, reported $0), AI Horde/Gemma exact PONG (7.756 s, previously 15.486 s), and Pollinations Classic text exact PONG (2.381 s; 45-second gap still applies between its requests). These separate calls reproduce successful text, not uptime; none qualifies as a new verified provider. OVHcloud was not retried. Never project Linux-cloud latency onto the Mac's route.

Of the newly documented candidates, **Munito** is the strongest next independent integration candidate: no purchased balance needed for a phone-verified free account, but it does require its own API key. Its Qwen model documents tools and JSON Schema, 4M input+output tokens/day per org/model, and 15 RPM / 30K input TPM / 4K output TPM, subject to spare capacity. Qwen's model context is 262,144, but the Free tier enforces 256,000 joint tokens; neither is the daily quota. Keep no funds/card/top-up/paid overflow. [Free-tier conditions](https://docs.munito.ai/pricing) · [limits](https://docs.munito.ai/rate-limits) · [model](https://docs.munito.ai/models/qwen-qwen3-8-27b).

**Free.ai** has a no-card account with confirmed email, 30K daily vendor credits and a separate 1,000/month request limit; start only with its self-hosted model IDs and no BYOK or premium models. **LLM.kiwi** documents a €0 no-card tier and direct `hrllm`, but no fixed numeric free throughput; route identity and inference are unverified. **SEA-LION** is a useful evaluation option, not a production reserve: the issuer calls its free key a non-production trial. These four records are documentation, not new live verifications. [Free.ai API](https://free.ai/api/) · [Kiwi limits](https://docs.llm.kiwi/limits) · [SEA-LION trial](https://sea-lion.ai/blog/announcing-sea-lion-v5-our-largest-model-frontier-level-performance-and-open/).
