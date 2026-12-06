# Control channels
ChatGPT in this browser session acts as an external planning and review supervisor, using its existing GitHub access. It cannot reach the local machine directly. The local Agent OS coordinates available free inference. We do not assume any free model is objectively the strongest; kilo-auto/free selects available free models according to Kilo. The local supervisor makes at most three inference calls per task: plan, draft and review. All share the quota ledger. These stages can use the same underlying model and are not independent verification. Coding agents, tool execution, automatic deployment and a frontier subscription-backed local model are not yet integrated with this supervisor.

## First test
From the existing checkout stop the previous launcher with Ctrl+C, then:
    git pull --ff-only
    bash start.sh --bridge-test
Open http://127.0.0.1:8765 and check Tasks. The worker polls GitHub for exact public issue #2 once per minute, checks its fixed title, body, author ID and state, and imports it once. It is an intentionally public, nonconfidential text-only test, using Kilo anonymous free inference. No real client data, credentials or tools are sent. The result remains local; it is not automatically posted to GitHub. If the task fails due to inference availability, submit a fresh owner task; the public test is deduplicated.

## Private mailbox
Create a private dedicated repository and grant the ChatGPT GitHub connector access to it. Configure a separate narrowly scoped read-only GitHub credential for the local receiver (gh must already be installed and authenticated; do not share tokens in chat or Git). Verify the correct gh account and scope. Start with AGENT_OS_MAILBOX_REPO=owner/private-repo and AGENT_OS_MAILBOX_AUTHOR_ID=<numeric owner id> in the environment. The receiver checks repository privacy, author, prefix [Agent OS], open state, and deduplicates by issue number. Private jobs are local-only text analysis. No remote commands, attachments, automatic result publishing or processing of comments. The first implementation only polls the latest 100 open issues.

## Direct local MCP
task_mcp.py is a deliberately small stdio server with submit_task, list_tasks, task_result, cancel_task. Only local analysis jobs submitted through this MCP are visible; no arbitrary shell, filesystem, screenshots or credentials. Use the same state directory as the running Agent OS (not the demo state unless explicitly configured). Set absolute Python executable and task_mcp.py paths in a trusted local MCP client such as Codex. Do not expose it on a public listener. The existing control_mcp.py is separate and not automatically enabled.

OpenAI web full custom MCP support is documented for Business/Enterprise/Edu, not Plus. Secure MCP Tunnel is an option for eligible clients; no tunnel or web plugin has been installed. Official subscription-backed inference through Sign in with ChatGPT is a separate integration to investigate under its documented eligibility and authorization flow. No token copying or session scraping.

Sources:
- https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt
- https://developers.openai.com/api/docs/guides/secure-mcp-tunnels
- https://developers.openai.com/siwc/token-sharing-open-source/preview-limitations
- https://kilo.ai/docs/gateway/models-and-providers
