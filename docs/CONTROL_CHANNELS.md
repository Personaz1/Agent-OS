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


## Opt-in public test acknowledgment
The local worker can now send a fixed acknowledgment to public Issue #2, using an already-authorized GitHub CLI account with the matching owner ID. It sends only a constant sentence indicating successful nonempty inference, never the model result, private task content, diagnostic detail, account tokens or host paths. It verifies the original issue text and author again and deduplicates acknowledgments. It is off by default.

    gh auth status --hostname github.com
    AGENT_OS_MAILBOX_RECEIPT=1 bash start.sh --bridge-test

If the earlier public test already succeeded, the existing reviewed job can supply the acknowledgment; no additional inference is needed. The GitHub CLI must be installed and authorized by the owner. Do not copy tokens into Git or ChatGPT. This is a fixed smoke-test receipt, not a general bidirectional task channel. Private result publishing remains unimplemented.

## Local execution and health observability
Task history now persists the most recent 200 progress events per task. The UI can display the timeline and refresh it while the job runs. Provider cards show observed calls, successful responses, mean successful response time over 24 hours, and last outcome. Up to 2000 observations per provider are retained locally. A configured provider is not necessarily usable; a nonempty answer is not proof of answer quality. Metrics start with new requests after this update; earlier tests are not backfilled.


## Private result return (explicit owner release)

Private mailbox intake now records the numeric repository and issue IDs, owner ID and source binding for each newly imported task, and requires explicit private visibility (not internal). Old imports without this binding remain local. To enable the result return path, configure the existing dedicated private mailbox and add AGENT_OS_MAILBOX_RETURN=1 to the launcher environment. The local GitHub CLI must authenticate to github.com as the configured owner, with issue read/write access limited to the mailbox; a read-only credential cannot publish. Do not copy tokens into this repository.

Only a completed, local Ollama analysis job imported from the bound private mailbox can be released. In the task card, open the GitHub preview, review the entire exact comment and destination, then explicitly confirm publication. The backend checks the original issue contents, numeric IDs, author, open state, repository identity and explicit private visibility again, and binds approval to a SHA-256 fingerprint of the original request and exact result. Comments contain the bounded model result as literal fenced text; there is no automatic secret detection or redaction. Oversized results are rejected, not silently truncated. The owner must inspect all contents before release. Local state records the confirmed GitHub comment ID; an explicit retry can reconcile a matching comment after an ambiguous response. No automatic retry or posting of unrelated tasks, client data, credentials, history or public results.

Repository visibility or permissions can change after a check or after publication; GitHub does not provide an atomic conditional private-only comment operation. Use a dedicated private repository with restricted membership and visibility management. The full result will persist in GitHub and be accessible to authorized collaborators and integrations. The code does not create a repository, provision credentials, connect the ChatGPT GitHub integration to it, or execute remote commands. Live delivery has not been tested; CI uses mocks. The fixed public smoke-test receipt remains separate.


## Saved private mailbox profile

After the owner creates a dedicated private personal repository with Issues enabled and authenticates gh to github.com, configure it once:

    .venv/bin/python mailbox_config.py --repo OWNER/PRIVATE-REPO --allow-return
    .venv/bin/python mailbox_config.py --check
    bash start.sh --mailbox

The setup probes account identity, repository ownership, numeric ID, explicit private visibility, and issue read access. It stores only the repository binding and return preference in a mode-0600 local JSON file. It does not create repositories, save tokens, test comment-write permission, post comments, or change GitHub access. Omit --allow-return for intake only. The saved profile is loaded by the dedicated launcher mode, revalidated at startup, and checked during subsequent polling and result release. Existing environment-based configuration remains supported. The live private mailbox and connector access still require owner setup and a round-trip test.


## Read-only round-trip verification

After configuring the saved private mailbox and starting the worker, use a fresh, nonconfidential issue authored by the configured owner, with title prefix [Agent OS]. For example, request a short explanation of a checksum. The following command checks a specific issue without importing it, running inference, publishing data, or altering the local job database:

    .venv/bin/python mailbox_diagnose.py --issue 1

Replace 1 with the actual issue number. The diagnostic revalidates the saved repository and account, reads the exact issue, locates the immutable local job binding, checks the task state and, if released, compares the remote comment author, issue URL, comment ID and full approved comment against the local delivery record. It prints only the stage and, when verified, the numeric comment ID. Typical stages are awaiting_import, local_queued, local_running, local_failed, awaiting_owner_release, return_disabled, request_changed, remote_receipt_mismatch, and round_trip_verified. Exit code 0 means the round trip is verified; 2 means incomplete or blocked. It does not prove semantic correctness, ChatGPT connector access to the private repository, or real-time reachability from this chat. The current CI tests simulate the GitHub responses and local result.


## Free-cloud mailbox operation

Use `bash start.sh --mailbox-cloud` for the already configured private mailbox when local inference is not wanted. This explicitly authorizes third-party inference of newly imported mailbox task text. Anonymous Kilo is enabled, with other configured free-only providers as fallbacks. No Ollama request is made for cloud-authorized mailbox jobs. Existing failed bound analysis jobs may be explicitly retried in this mode, which changes their external-inference flag after checking the saved binding. The worker checks the original GitHub request and private repository again before sending text. Do not put secrets or confidential customer data in a cloud-mode task. The result uses the existing owner-reviewed private release path; no paid route is enabled. Normal `--mailbox` remains local-only. On an existing environment, the cloud launcher skips repeat dependency installation and test execution.


### Anonymous inference fallback

Cloud mailbox mode enables the documented anonymous OVHcloud and AI Horde adapters, with no user keys or account creation. The fallback sequence is Kilo, OVHcloud (Qwen3.6-27B), AI Horde (available chat model discovered from its official model catalog), then any explicitly configured free-account providers. No credentials are sent to OVHcloud; AI Horde uses its documented public anonymous credential. The conservative local limits are 100 requests/24h and 2/min for OVHcloud, 30/24h and 1/min for Horde; they do not represent guarantees of service availability. The Kilo read timeout becomes 45 seconds with anonymous alternatives enabled, followed by a short cooldown on timeout or network failure. AI Horde uses volunteer workers: send only nonconfidential text. These integrations follow documented interfaces; actual live requests from the user's host still need confirmation.

Sources:
- https://docs.ovhcloud.com/en/guides/public-cloud/ai-machine-learning/ai-endpoints-getting-started
- https://docs.ovhcloud.com/pl/guides/public-cloud/ai-machine-learning/ai-endpoints-virtual-models
- https://haidra-org.github.io/AI-Horde/how-to/send_chat_completions/
