# Live swarm integration

This milestone adds real Gemini and Groq HTTP adapters, independently metered in the existing SQLite ledger. Kilo anonymous, OpenRouter free and Ollama remain available. No mock inference in live mode.

## Quick start (no API key)

Stop the previous local launcher with Ctrl+C. From a clean working tree:

    git fetch origin
    git switch agent-os/live-swarm
    bash start.sh --free

Open http://127.0.0.1:8765. Select Supervisor in Tasks, explicitly allow cloud inference for public/nonconfidential text, submit a task. One planner, three role workers (concurrent for cloud, serial for local), one reviewer. Partial worker failures are shown in result JSON. These are bounded text workers, not unrestricted coding or computer-use agents.

## Optional additional free accounts

Create a dedicated Google AI Studio project WITHOUT linked billing and a Groq Free organization. Verify free availability in your account first. Never enable billing on these accounts. Local flags are owner attestations, not remote billing verification.

    export AGENT_OS_GEMINI_ENABLE=1
    export AGENT_OS_GEMINI_FREE_ACCOUNT_CONFIRMED=1
    export AGENT_OS_GROQ_ENABLE=1
    export AGENT_OS_GROQ_FREE_ACCOUNT_CONFIRMED=1

Enter GEMINI_API_KEY and GROQ_API_KEY in the local shell or a trusted local secret manager, never in Git, chat, logs or issue text. Launch from that same environment. To avoid shell history on macOS zsh, use:

    read -rs 'GEMINI_API_KEY?Gemini key: '; export GEMINI_API_KEY; echo
    read -rs 'GROQ_API_KEY?Groq key: '; export GROQ_API_KEY; echo

Single-call cloud fallback order: Kilo anonymous, Gemini 3.5 Flash-Lite, Groq Qwen 3.8 27B, OpenRouter free. The supervisor uses role-specific preferences instead: Groq planner, distinct available providers for three workers, and a reviewer different from the planner where possible. Disabled, exhausted and cooling-down pools are skipped; a failing preferred provider falls back to another eligible pool. These preferences are heuristic, not validated quality rankings. Explicit cloud routing does not transmit private profile/history; client jobs remain local. Each provider has local rolling limits; these are not provider quota estimates. No account rotation. Remove the enable flags to disable an adapter.

## One-time local setup

    bash start.sh --setup

The interactive wizard requests Gemini, Groq and OpenRouter keys only after explicit free-account confirmation. Enter skips a provider, r removes a saved key. The private file ~/.agent-os/provider-credentials.json is mode 0600, outside Git, and is plaintext (not a keychain). Launch and diagnostics load it automatically. No existing Hermes/OpenClaw credentials are inspected or copied. To change configuration, stop and run the wizard again.

## Actual verification

    AGENT_OS_KILO_ENABLE=1 .venv/bin/python diagnose.py --provider kilo
    .venv/bin/python diagnose.py --provider gemini
    .venv/bin/python diagnose.py --provider groq
    .venv/bin/python diagnose.py --provider all

The probes never silently switch providers and consume real request quota. An OK means a nonempty HTTP model response, not correctness. Offline unit tests mock HTTP explicitly; no live claim is made until the owner's probe succeeds.

    .venv/bin/python -m unittest discover -s tests -v

Sources checked 2026-12-07:
- https://kilo.ai/docs/gateway/authentication
- https://kilo.ai/docs/gateway/models-and-providers
- https://ai.google.dev/gemini-api/docs/pricing
- https://ai.google.dev/gemini-api/docs/openai
- https://console.groq.com/docs/rate-limits
- https://console.groq.com/docs/api-reference

Remaining: real macOS/provider smoke test, durable child-task records, diversity-aware routing, isolated tool runners, autonomous execution and review gates. Do not represent these as complete.


## Adaptive routing
Role preferences are cold-start priors, not model rankings. After at least three observed calls within 24 hours, routing adjusts the prior using smoothed transport success, mean successful latency, confidence capped at 12 calls, and remaining local quota fractions. Diversity across workers remains a higher-priority constraint. All actual reservations remain atomic. This is bounded deterministic adaptation; it does not change policy, permissions, model configuration, or code. It does not evaluate factual accuracy or reasoning quality. Cold-start providers retain their priors. Evolution Lab receives only aggregate seven-day operational statistics and job counts; no client or owner message content is added.
