#!/bin/bash
set -euo pipefail
engine="${1:-}"
case "$engine" in opencode|kilo) ;; *) exit 2 ;; esac
export HOME=/tmp/agent-home
export XDG_CONFIG_HOME="$HOME/.config"
export XDG_CACHE_HOME="$HOME/.cache"
export XDG_DATA_HOME="$HOME/.local/share"
export OLLAMA_HOST=127.0.0.1:11434
export OLLAMA_MODELS=/models
export OLLAMA_NO_CLOUD=1
mkdir -p "$HOME" /work/project "$XDG_CONFIG_HOME"
# Snapshot is prepared by owner; never bind the live checkout or host home.
cp -R /input/. /work/project/
cd /work/project
# Isolate common project agent configuration from this prototype.
rm -rf .git .opencode .kilo opencode.json opencode.jsonc kilo.json kilo.jsonc
prompt="$(cat)"
ollama serve >/tmp/ollama.log 2>&1 &
server=$!
trap 'kill "$server" 2>/dev/null || true' EXIT
for i in $(seq 1 30); do
  if curl -fsS http://127.0.0.1:11434/api/tags >/dev/null; then break; fi
  sleep 1
done
curl -fsS http://127.0.0.1:11434/api/tags >/dev/null
# Model name is validated by host. No API credentials, no network.
config="$(printf '{"model":"local/%s","provider":{"local":{"npm":"@ai-sdk/openai-compatible","name":"Local Ollama","options":{"baseURL":"http://127.0.0.1:11434/v1"},"models":{"%s":{"name":"Local model"}}}},"permission":{"*":"deny","read":"allow","glob":"allow","grep":"allow","edit":"allow","bash":"deny"}}' "$AGENT_OS_RUNNER_MODEL" "$AGENT_OS_RUNNER_MODEL")"
mkdir -p "$XDG_CONFIG_HOME/$engine"
printf '%s' "$config" > "$XDG_CONFIG_HOME/$engine/$engine.json"
case "$engine" in
 opencode) opencode run --model "local/$AGENT_OS_RUNNER_MODEL" --format json -- "$prompt" ;;
 kilo) kilo run --auto --model "local/$AGENT_OS_RUNNER_MODEL" --format json -- "$prompt" ;;
esac
printf '\n--- UNTRUSTED REVIEW DIFF ---\n'
set +e
diff -ruN --exclude=.git --exclude=.opencode --exclude=.kilo --exclude=opencode.json --exclude=opencode.jsonc --exclude=kilo.json --exclude=kilo.jsonc /input /work/project
rc=$?
set -e
if [ "$rc" -gt 1 ]; then exit "$rc"; fi
