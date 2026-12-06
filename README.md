# Agent OS

Local-first control plane for AI agents, free inference pools and owner-authorized computer/server operations.

## Goals
- A local dashboard and chat with quota-aware inference and task execution.
- A standard MCP interface for ChatGPT, Codex and other compatible clients.
- macOS screen capture and input, scoped filesystem access, and configured SSH diagnostics.
- Separate model providers from agent runtimes; never silently fall back to paid inference.

## Security model
Owner-operated, no public listener, no administrator privileges, no unattended arbitrary shell, no credential extraction. Desktop access is opt-in and interactive; local native approval is required for screen capture and input. Only explicitly configured workspace roots and SSH aliases are accessible. Secrets remain on the host. A model's response is untrusted data, not authorization.

## First milestone
Implement a runnable local MCP server, dashboard and free-only provider router. Remote hosting, full task DAG, agent sandboxing, and OAuth are subsequent milestones. Do not expose this prototype to the internet.

See docs/ARCHITECTURE.md for design and docs/SETUP.md for installation.
