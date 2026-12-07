# Hermes and Ouroboros integration

Hermes is an actual CLI runner, not an LLM role. Agent OS uses an independently reviewed, locally built image, with the upstream one-shot CLI and only file/terminal toolsets. It does not reuse the owner's existing ~/.hermes, tokens, skills, MCP, active sessions, or subscriptions. It has no network, host shell, Docker socket or live repository mount. The selected model runs through Ollama inside the same disposable container. Output and diff are untrusted; no apply, commit, push or deployment.

## Setup (explicit owner action)

Review the official Hermes and Ollama container releases. Pick exact digest-pinned images supporting your platform. Dockerfile.hermes deliberately has no default image tag. With HERMES_IMAGE and OLLAMA_IMAGE set to reviewed repository@sha256:... references, build:

    docker build -f runtime/Dockerfile.hermes --build-arg HERMES_IMAGE="$HERMES_IMAGE" --build-arg OLLAMA_IMAGE="$OLLAMA_IMAGE" -t agent-os-hermes:reviewed runtime
    export AGENT_OS_HERMES_IMAGE="$(docker image inspect --format '{{.Id}}' agent-os-hermes:reviewed)"

Prepare ~/.agent-os/models with an owner-reviewed local Ollama model directory and set AGENT_OS_RUNNER_MODEL to an installed tool-capable model. Prepare an owner-reviewed snapshot in ~/.agent-os/snapshots/Agent-OS. Do not copy .git, credentials, personal files or dependency directories. Start Agent OS with the environment above and choose Hermes / offline in Tasks.

The first useful smoke test is a tiny disposable snapshot containing a README; ask Hermes to edit that file only, and inspect its output and diff. The Dockerfile and CLI contract are based on current upstream documentation but have not been built or executed on macOS/arm64. Compatibility of the upstream binary/library paths, tool calls, memory limits and model must be verified before trusting it. The offline unit tests check command construction and policy, not actual inference.

## Ouroboros-inspired development campaigns

Reference: razzant/ouroboros, not Q00. We adopt durable identity, reviewed intentions and snapshot-bound changes, not all of its runtime or permission modes.

1. Evolution Lab proposes an improvement based on measured operational evidence.
2. Owner reads the proposal and selects Campaign Hermes.
3. Preview binds the reviewed snapshot SHA256, exact local image ID and model name.
4. Approval queues one isolated Hermes campaign. Duplicate approvals and concurrent campaigns are denied.
5. The worker rechecks the binding immediately before dispatch.
6. Hermes produces a review-only diff from its disposable copy. Human inspection and independent tests are still required. Do not apply a diff merely because Hermes claims tests passed.

This is not yet a full autonomous self-modification system. Source snapshots are owner-prepared, not immutable against concurrent host writes. The model name does not bind the model weight digest. Protected-file instructions in the prompt are advisory within the disposable copy; no patch is automatically applied. A deterministic protected-path diff gate, isolated independent test execution, rollback and exact immutable snapshot/weight binding are next milestones. Upstream code is not automatically downloaded, installed or trusted.

References:
- https://hermes-agent.nousresearch.com/docs/reference/cli-commands
- https://hermes-agent.nousresearch.com/docs/reference/toolsets-reference
- https://hermes-agent.nousresearch.com/docs/user-guide/docker
- https://github.com/razzant/ouroboros
- https://github.com/razzant/ouroboros/blob/main/BIBLE.md
- https://github.com/razzant/ouroboros/blob/main/docs/CHECKLISTS.md


## Independent candidate review, first scope

Campaigns are currently limited to editing existing README.md and ordinary Markdown files under docs/. The host treats Hermes stdout as an untrusted submitted candidate, not an attestation of what actually happened in the container. A strict unified diff reconstructor checks allowed paths, exact baseline context, hunk positions, file count and size, rejects missing/ambiguous markers, renames, additions, deletions and symlinks, and reports before/after SHA256 for each reconstructed file. The approved snapshot binding is checked before and after review. Blocked candidates remain visible but are marked failed. Nothing is written or executed by the review step. This supersedes the earlier unrestricted review-only campaign output; protected files are excluded by a deterministic host gate. It does not evaluate factual correctness, build the runtime, establish actual container worktree provenance, or run candidate tests. Independent sandboxed code tests, immutable snapshot storage and deployment approval remain future work.


## Runtime acceptance test

After building the revised image and setting its immutable local ID as above:

    .venv/bin/python hermes_smoke.py
    .venv/bin/python hermes_smoke.py --run

The first command is read-only preflight (local Docker daemon, pinned image, model manifests). The second requires explicit execution and creates a random challenge in a temporary synthetic snapshot. It uses the real Hermes CLI with a local model and no network. The runner holds its disposable tmpfs briefly after the turn; the host independently reads the fixed README path using a bounded docker exec command, compares exact bytes and verifies the baseline is unchanged. The container is removed afterward. No real project is used. A PASS confirms the observed file edit, not general agent quality or isolation against a malicious Docker image. The test does not download anything, copy credentials, or connect to the existing Hermes gateway. The image must be rebuilt after changes to hermes-runner.sh; using the old image will fail readback. The upstream CLI's current gateway-backed one-shot contract, including --safe-mode, --ignore-rules and explicit --in, is documented at https://hermes-agent.nousresearch.com/docs/reference/cli-commands. Compatibility in the restricted Docker image remains unverified until the real test runs.


## Repeatable local setup

The owner can now prepare a persistent Hermes binding using already-present official Docker images and a selected, already-downloaded Ollama model. Inspect available local image digests and choose trusted references, not mutable tags:

    docker image ls --digests
    ollama list

With explicit digest-pinned official references and a verified local model tag:

    .venv/bin/python hermes_setup.py --hermes-image "$HERMES_IMAGE" --ollama-image "$OLLAMA_IMAGE" --source "$HOME/.ollama/models" --model qwen2.5-coder:3b
    .venv/bin/python hermes_smoke.py --run

Substitute the actual installed model and source directory. The setup checks local images, builds with network disabled for build steps, copies only the model's manifest and referenced blobs with SHA256 verification, and stores the resulting image ID and model name in ~/.agent-os/hermes-runtime.json (mode 0600). It does not import the existing Hermes configuration, install Docker, intentionally download images or models, overwrite mismatching blobs, or use a paid API. BuildKit resolution of base-image metadata depends on the local Docker installation. Environment variables still override the saved runtime selection. Model copies require sufficient free disk space. The utility supports standard Ollama library model:tag manifests. An actual macOS build and real file-edit smoke test remain necessary.
