# Local installation (macOS)
Prototype; no public network binding. Requires Python 3.11+.

```sh
git clone -b agent-os/orchestration https://github.com/Personaz1/Agent-OS.git
cd Agent-OS
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python agent_os.py
```

Open http://127.0.0.1:8765 in a local browser. To use chat and reply drafts, install Ollama, start it, and run `ollama pull qwen2.5:3b`. Set AGENT_OS_LOCAL_MODEL to another installed model if desired.

Enroll an approved contact in the dashboard (e.g. channel=manual, sender=ExampleContact, project=ExampleProject). Manually import a message/transcript, then generate a draft. No messages are sent by the prototype. Manual names are owner labels, not verified WhatsApp identifiers.

## First launch without models

Run `bash start.sh --demo` in the checked-out branch. The dashboard and worker start together, with deterministic fixture responses and a separate state directory. No real inference, external runtime or MCP is started. This validates the interface and task flow, not model quality. For real local inference, run `bash start.sh` after preparing Ollama.

## MCP
Create a dedicated project workspace, containing only files intended for agent access:
```sh
mkdir -p ~/AgentOSWorkspace
```
Configure your local MCP client to launch the absolute path to Agent-OS/.venv/bin/python with argument /absolute/path/to/Agent-OS/control_mcp.py. Set AGENT_OS_WORKSPACE to the dedicated workspace. AGENT_OS_DESKTOP=1 enables native per-call approval; grant macOS Screen Recording and Accessibility only to the appropriate local process. Optional: install cliclick via Homebrew for one-click operation. The click location may change after the approval dialog; verify foreground window and use only for non-sensitive actions. For SSH, set AGENT_OS_SSH_ALIASES to comma-separated preconfigured aliases; preverify host keys and use restricted server credentials. No arbitrary remote commands.

For Codex, consult its MCP configuration documentation. For ChatGPT web, full custom MCP support is plan-dependent; the current OpenAI help article lists Business and Enterprise/Edu. Secure MCP Tunnel needs an eligible workspace and an authenticated streamable HTTP MCP server; this prototype currently provides stdio only. Do not expose it directly on a public port. See docs/ARCHITECTURE.md.

## Validation checklist
- Start dashboard, verify it binds to 127.0.0.1 only.
- Import an enrolled contact message; reject an unknown contact.
- Stop Ollama; chat fails without a paid fallback.
- Start MCP in a compatible client; list tools and verify workspace traversal rejection.
- Deny screenshot prompt; no screenshot returned.
- Try SSH with an unconfigured alias; reject.
- Confirm no WhatsApp sending or external model calls occur.

Actual macOS and provider end-to-end testing has not been performed by the authoring assistant.
