# Agent runtime milestone

OpenCode and Kilo have implemented experimental adapters. Cline, Goose, Hermes, OpenClaw and Codex are registered as planned, not operational. This milestone uses offline local inference only for coding, independently of the external free-text router. It avoids any unexpected API spend and protects the live repository. CPU inference in Docker may be slow on Apple Silicon; a restricted host inference broker is the next optimization.

## Prepare

Use a local Docker daemon (Docker Desktop or Colima), not a remote Docker context. Review base images and CLI versions first. For reproducible builds set NODE_IMAGE and OLLAMA_IMAGE to trusted image digests. Build requires network; runtime never does.

    docker build -t agent-os-runtime:local \
      --build-arg OPENCODE_VERSION=<reviewed-version> \
      --build-arg KILO_VERSION=<reviewed-version> runtime

Replace placeholders with actual versions; do not copy the command verbatim. Pin the resulting local image ID:
    
    export AGENT_OS_OPENCODE_IMAGE="$(docker image inspect -f '{{.Id}}' agent-os-runtime:local)"
    export AGENT_OS_KILO_IMAGE="$AGENT_OS_OPENCODE_IMAGE"

Prepare the local model in a dedicated directory using Ollama (not the entire host home or credentials). Set AGENT_OS_RUNNER_MODEL to an installed **local** tool-capable model; default qwen2.5-coder:3b is an illustrative small model and may lack adequate tool support. The runtime mounts models read-only. Verify permissions, arm64 compatibility, CLI config schema and model tool support with a disposable example first. Do not copy production keys, client records or other secrets into a snapshot.

    mkdir -p ~/.agent-os/snapshots/demo ~/.agent-os/models
    printf 'hello\n' > ~/.agent-os/snapshots/demo/example.txt

After preparing model files, start dashboard and worker as in ORCHESTRATION.md, with the same environment. Select demo and OpenCode or Kilo. Request a small file edit. Inspect result; agent logs and diff are untrusted. No automatic apply or commit. Coding requests from client inbox are rejected. External inference checkbox must be off for coding tasks.

## Isolation

The host only accepts configured immutable local image IDs, simple project slugs and dedicated snapshot paths. No network, no host shell, no Docker socket in container, no credentials inherited, non-root UID, read-only root, two read-only mounts, temporary writable filesystems, CPU/memory/PID constraints, 600-second time limit and bounded output. The host Docker daemon is privileged infrastructure; this is not a formal security boundary for adversarial code. Use a disposable VM for high-risk repositories. The worker does not launch a container for unknown engines or automatic client-derived tasks.

The first version disables shell execution inside the agent configuration. It is intended for simple file edits, not full builds. Review output manually and run independent tests before applying any changes. Diff can include untrusted content, never execute it automatically.

## Verification

Offline unit tests validate construction of the Docker command, project scope, image pinning and queue policies. Live Docker build, real CLI inference and macOS end-to-end testing remain unverified.

Upstream docs:
- https://opencode.ai/docs/cli/
- https://opencode.ai/docs/providers/
- https://kilo.ai/docs/code-with-ai/platforms/cli
- https://kilo.ai/docs/code-with-ai/agents/custom-models
