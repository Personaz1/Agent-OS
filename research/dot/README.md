# Agent OS research: zero-spend inference

Issue #4, 2026-12-07. Research files only; no runtime/UI/prod code changes. No credentials were requested, no paid requests or subscription capacity consumed, and no agent CLI was launched.

- **Integration:** [registry.json](registry.json) (v1), reproducible via `python build_registry.py --check`. The two TSVs are editable source rows. Each row has an eligibility class, protocol, exact endpoint when applicable, credential variable or no-key mode, model candidates, scope/quota, spend constraints, tool support, privacy/region rules, and official links.
- **Evidence:** [public catalog probes](public-probes.json) and [Kilo inference](kilo-live.json) are separate from official documentation. HTTP 200 on catalog is not proof of inference or tools. Paid-only and retired services stay in the registry as negative evidence, not available routes.
- **Probes/tests:** `python probe.py` is read-only catalog GET; opt-in anonymous POST flags separately documented by `--help`. Probes follow no redirects, use only a fixed URL allowlist, do not read secrets, and persist no raw payloads. Run `python -m unittest -v` here to test fail-closed and catalog guards offline.

## Integration decision

Start with loopback local inference for confidential prompts (pre-installed licensed models; local compute has its own cost). Use **anonymous Kilo only for explicit synthetic/public tasks**: observed exact response cost $0, but tested free catalog can train on prompts and a tool probe hit the shared upstream rate limit despite the documented per-IP ceiling. **Pollinations Classic** also returned exact PONG keylessly (6.472 s); it is best effort, serialized and recommended by the publisher mainly for existing apps, not a bulk production backbone. Use OpenRouter pinned `:free` or Groq on isolated nonbillable configurations after validating exact model/entitlement; explicit regional eligibility for Gemini, never assume ChatGPT/other subscriptions include API. OpenCode free chat is native-client-only, not an external adapter. Mistral Free is not an API tier. Native clients do not constitute independent downstream capacity: tag budgets by billable account and upstream pool.

Before routing, require account plan/current quota, model ID and actual request features, allowed endpoint, privacy scope and zero-spend attestation. For OpenRouter pin zero **both** input and output in current catalog, disable plugins/BYOK/multi-model shortcuts, use required-parameter routing and explicit allowed provider when verified; do not rely on permissive defaults or an apparent free prefix. In OpenCode do not impersonate the native client. Unknown price/feature/entitlement means route disabled. Provider price metadata after a request is evidence, not a prevention control. The registry does not auto-enable any routes.

Fallback: wait on 429 using bounded jitter / Retry-After or an independently healthy allowed route, never parallel-spam a shared pool. 401/403/402 generally disable until reverified; Pollinations Classic uses 402 also for exhausted free allowance: cool down without paying; never handle any x402 payment challenge. For transient network/5xx fail over only before streamed output and before any side effect. Never retry a write action merely because the model connection failed. Use an overall timeout, circuit-breakers per upstream group, and no native fallback/subagent/title/embedding calls unless explicitly denied paid routes.

## Model capability and runtime gates

Each PONG smoke test measures one wall-clock latency and format compliance, not quality or median speed. The 128-token cap includes reasoning; lower caps can yield HTTP 200 with no usable content. For repeatable comparison pin endpoint/model, input and caps; log sanitized status, exact output match, cold/warm TTFB or streaming TTFT, wall-time, counts, errors, quota scope and timestamp. Run separately and sparingly across short text accuracy, JSON validation and a no-side-effect local function with exact argument validation, followed by a tool-result turn. Don't benchmark account-only inference without a confirmed no-cost authorized account, or register/ask for credentials. Provider-advertised speed and tool support are not measured Agent OS performance.

The CLI contracts document supported noninteractive patterns, not validated installations. Confirm the installed version and flags, use argv (never shell interpolate untrusted prompts), prefer stdin, clean temporary HOME and workdir, isolated role credentials, deny execution/writes/network-facing tools by default, hard outer deadline and bounded output. Parse terminal result and exit status; hold ambiguous runs. OpenClaw deployed variants differ in flags; Cline requires opt-out from prompt-only YOLO; Goose chat-only is the conservative first test. Codex remains disabled by explicit scope.

### HTTP diagnostics (2026-12-07 follow-up)

Status and `retry_after_s` remain available when a gateway returns HTML, an empty body, a truncated/oversize response, or malformed JSON. Both standard Retry-After formats (seconds and HTTP-date) are supported. `body_state` reports parsing separately; a malformed HTTP 200 must not be interpreted as a verified empty model catalog or successful inference. Regression tests do not send HTTP requests.

### Anonymous tool-call round-trip

See [tool-roundtrip.json](tool-roundtrip.json) for model-specific sanitized evidence
and [tool_roundtrip.py](tool_roundtrip.py) for the opt-in experiment. The prompt requires
one synthetic addition call with fixed typed data; the model has no shell, filesystem,
network tool, or other action. The script rejects missing/multiple calls, unexpected
tool names, duplicate JSON keys, extra/missing arguments and unsafe call IDs. A validated
call is answered with an unpredictable local receipt under the same call ID; the final turn
must reproduce that receipt exactly and not emit another call. Recorded evidence retains
the receipt hash, not the raw model output or IDs. One observed run tests compatibility,
not uptime, agent quality, or task success at scale.

The experiment never sends an API key, invokes no provider-hosted tools, follows no
redirects and never pays or retries automatically. It allows a maximum of two explicit
requests per route following an anonymous live catalog check; Pollinations Classic waits
46 seconds between requests. These tools are for synthetic and approved public data only.
Do not infer model-level support from a vendor's catalog flag, or use one route's result
as approval for its other models. The research registry does not enable any route.

| Route | Tested model | Tool turn | Result turn | Cost evidence |
|---|---|---:|---:|---|
| Kilo | `nvidia/nemotron-3.5-lightning:free` | 5.550 s | 6.550 s | Reported $0 for both requests |
| Pollinations Classic | `openai-fast` | 7.369 s | 6.586 s | Anonymous, no payment path; API did not report cost |

Both passed the strict tool and final receipt checks once. Times exclude catalog and
the mandatory rate-limit gap (46 s in the second route). For this two-turn pattern,
Kilo is the better first candidate for eligible, non-sensitive traffic; its documented
IP ceiling is not a guarantee of upstream availability. Pollinations is a slow reserve,
not a replacement within the registry's normal 30 s deadline. Neither is production
approved or auto-enabled. The prior Liquid 429 remains in its own evidence file.

### Kilo: a successful transport is not a successful task

[Mini-benchmark results](mini-bench.json) · [reproduce](mini_bench.py) · [API](https://kilo.ai/docs/gateway/api-reference). Single anonymous runs of the same three fixed synthetic tasks for `nvidia/nemotron-3.5-lightning:free`, no response-format constraint, tools, retry, or payment. Exact typed JSON was graded; nonterminal/truncated content was not accepted even on HTTP 200.

| max_tokens | Passed / attempted | Median HTTP 200 wall time | Truncations |
|---:|---:|---:|---:|
| 384 | 1 / 3 | 4.990 s | 2 |
| 768 | 2 / 3 | 6.602 s | 1 |

All six requests returned HTTP 200 with reported cost $0. At 768, the constrained-choice case used the entire cap as provider-reported reasoning tokens, finished `length`, and took 14.900 s. Only the JSON output was scored. The second sample does not establish a causal or general quality improvement: runs were sequential and unreplicated. Agent OS should record HTTP success separately from task success, reject truncated output, and count completion plus reasoning against its deadline before considering an eligible fallback. For exact arithmetic and deterministic optimization, prefer a local function rather than raising the model cap indefinitely. No production config changes.

### Agent OS application path (not a direct inference probe)

[Operational evidence](agent-os-working-path.json) from [live-swarm `3f2b279`](https://github.com/Personaz1/Agent-OS/tree/3f2b279b6b6a7fc3088c58f05649f2edd26f4283). Booted a fresh Linux cloud copy on loopback; submitted one synthetic analysis task through its owner-authenticated API, ran the actual queue worker, and fetched the job state and progress. Unauthenticated state returned 403. The unmodified app's direct Kilo connection failed in this environment. With an explicit research-only transport for the managed HTTPS proxy, restricted to the single documented anonymous Kilo URL/alias, the next task reached `review`, returned the exact receipt and recorded provider Kilo in 3.739 s; upstream reported $0. The worker's normal transport and routing code were not changed in Git. That establishes queue → free inference → local result path here, not Mac/Hermes access, automatic approval or a persistent cloud installation.

[Free Compute Infrastructure](free_compute/README.md): new anonymous OVHcloud and AI Horde observations, Kilo/OpenRouter data snapshots, drift/rate-limit helpers, and separate remote executor contracts.
