# Live chat and identity

From the existing checkout stop the running launcher with Ctrl+C, then:

    git pull --ff-only
    bash start.sh --free

Open http://127.0.0.1:8765 and select **Бесплатное облако** in the chat composer. This is a real anonymous request to Kilo's kilo-auto/free endpoint, with shared local quota accounting. No API key is needed. Provider availability is not guaranteed. The current message and public SOUL.md are sent only after explicit consent; no saved conversation or private owner profile is transmitted. Do not enter personal or confidential material in cloud mode. Kilo's free endpoints may retain requests and responses; see https://kilo.ai/docs/gateway/models-and-providers.

For private multi-turn chat, start existing Ollama, check ollama list, select an already installed local model by setting AGENT_OS_LOCAL_MODEL, and choose **Локально · приватно**. The private owner profile and bounded recent chat history are then provided to that local model. Cloud mode intentionally has no saved history context.

Use **Личность и память** to view the public identity and save an owner-specific profile. The profile lives under the local state directory, not in Git. History is recorded in chat.sqlite and restored on reload. Demo has separate state. Clearing history removes rows logically, not a forensic secure erase.

Identity is separate from permissions. The chat is real inference, not yet an autonomous tool-executing agent. CLI runtime and MCP setup remain separate. No third-party MCP was added. The identity concept is inspired by the documented continuity principles of razzant/ouroboros; no source code copied.
