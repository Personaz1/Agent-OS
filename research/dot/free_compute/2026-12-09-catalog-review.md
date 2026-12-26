# Public catalog recheck · 2026-12-09 UTC

Compared `model_matrix.py` GET-only output to the December 7 baseline (Git blob `f377e8a1644ec3186803412c44636ed8d1cd343c`). The structural diff returned two entries for **one** new candidate, `meta/muse-ember-1.1:free`, in the [Kilo catalog](https://ai-gateway.kilo.ai/api/v1/models) and [OpenRouter catalog](https://openrouter.ai/api/v1/models). No existing eligible rows or sampled endpoint structures changed. The refreshed matrix is the new baseline.

- Both list zero prompt and completion charges and advertise tool calling and structured outputs. Kilo flags possible prompt training; OpenRouter lists mandatory reasoning. Neither lists a verified concurrency limit.
- A separate [official OpenRouter endpoint GET](https://openrouter.ai/api/v1/models/meta/muse-ember-1.1:free/endpoints) returned HTTP 200: `google-vertex/global` (Google) and `meta` (Meta), each with zero prompt and completion pricing. The same names appear in Kilo's upstream hints. Treat the two gateways as potentially correlated, not as independent capacity or independent reviewers.
- **Review only.** No inference, no token or account, no automated enabling, and no claim that OpenRouter's previous inference 429 has cleared. No OVH inference attempted.
- OpenCode's legacy and current catalog endpoints returned HTTP 403 to the anonymous cloud client. The documentation still restricts [free chat to the native OpenCode client](https://opencode.ai/docs/console/harnesses); the catalog observations do not show inference failure or justify routing through the gateway.
