# Agent OS — architecture

## Control plane
Owner dashboard, chat, task ledger, provider registry and MCP tools. The desktop and server execution planes are separate from messaging channels. Every operation has a principal, project, policy and audit record.

## Channels
Adapters normalize inbound events into {channel, external_id, sender, text, media, received_at}. Sender identity is verified by the adapter, never inferred from a display name. Mapping example: ExampleContact -> ExampleProject -> client role. Other approved contacts can map to other projects. Existing conversations remain in the owner's account; do not create a client portal or another WhatsApp identity. Unmapped contacts are ignored by default. No ingestion of private conversations in bulk.

Voice: download authorized media via the channel API, transcribe locally with whisper.cpp/faster-whisper, delete temporary audio; submit transcript to the same intake pipeline. Redact secrets and minimize retention. Channel data and prompts are untrusted. Client requests can propose tasks; cannot authorize terminal, deployment, payments, secrets, or cross-project access.

Reply pipeline: draft in owner's preferred language and tone -> review -> owner sends. Later, policy-approved low-risk technical clarifications may be sent via a supported adapter, with transparent delegated identity. No auto-send in v0.1. Pause per contact; owner messages take precedence. No personal conversations ingested without explicit opt-in.

WhatsApp: use official Business Platform/Coexistence when the owner's existing number is eligible. Personal WhatsApp has no supported general-purpose inbound API; do not assume session scraping or unofficial clients are permitted. Prototype uses manual message import. Telegram, email, web chat and other channels are adapter extensions. Verify signatures, deduplicate provider event IDs, and enforce contact allowlists before ingestion.

## Runtime
MCP stdio for local compatible clients; optional streamable HTTP behind supported authenticated tunnel in a later milestone. Full custom MCP in ChatGPT web depends on account entitlement; Codex/local clients are the fallback. No open inbound ports. Screen capture requires per-call native approval. Files restricted to explicit workspace; server diagnostics use exact configured SSH aliases and fixed commands, no arbitrary shell. Desktop input and deployment require separately scoped, owner-approved capability implementation.

## Model / agent separation
A provider is a quota pool; a runner is an agent engine. Registry tracks free/paid status, independent quota group, reset time, model availability, failure cooldown, tool support and project privacy policy. Do not retry endlessly, rotate accounts to evade limits or silently spend money. External providers are disabled until exact models and free conditions are verified by owner. Local Ollama is baseline. CLI adapters for OpenCode, Kilo, Cline, Goose, Hermes, OpenClaw are roadmap, not integrated in prototype. Sandbox each job, use separate Git worktrees, review changes and require approval for deploys.

## Roadmap
1. Local dashboard, SQLite inbox, manual event ingestion, owner-only MCP, local model chat.
2. Verified provider adapters + quota accounting, task DAG, isolated agent runners.
3. Channel adapters with signature verification and voice transcription, contact policy editor, reply drafts and owner review.
4. Approval-gated desktop input, SSH task runner, Git diff review, recovery, authenticated remote transport.

References:
- https://developers.openai.com/api/docs/guides/custom-mcp-server
- https://developers.openai.com/api/docs/guides/secure-mcp-tunnels
- https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt
- https://developers.facebook.com/docs/whatsapp/
- https://kilo.ai/docs/code-with-ai/platforms/cli
- https://opencode.ai/docs/cli/
