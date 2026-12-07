#!/bin/bash
set -euo pipefail
test "${1:-}" = hermes
export HOME=/tmp/hermes-home
export HERMES_HOME="$HOME/.hermes"
export XDG_CONFIG_HOME="$HOME/.config"
export XDG_CACHE_HOME="$HOME/.cache"
export XDG_DATA_HOME="$HOME/.local/share"
export OLLAMA_HOST=127.0.0.1:11434
export OLLAMA_MODELS=/models
export OLLAMA_NO_CLOUD=1
export TERMINAL_ENV=local
export TERMINAL_CWD=/work/project
export HERMES_NONINTERACTIVE=1
mkdir -p "$HERMES_HOME" /work/project "$XDG_CONFIG_HOME"
cp -R /input/. /work/project/
cd /work/project
rm -rf .git
cat >/tmp/owner-task.txt
ollama serve >/tmp/ollama.log 2>&1 &
server=$!
trap 'kill "$server" 2>/dev/null || true' EXIT
for i in $(seq 1 30); do
  if curl -fsS http://127.0.0.1:11434/api/tags >/dev/null; then break; fi
  sleep 1
done
curl -fsS http://127.0.0.1:11434/api/tags >/dev/null
hermes --in /work/project chat --safe-mode --ignore-rules --oneshot --source tool --provider custom --base-url http://127.0.0.1:11434/v1 --api-key local-only --model "$AGENT_OS_RUNNER_MODEL" --toolsets file,terminal --max-turns 12 --query-file /tmp/owner-task.txt
printf '\n--- UNTRUSTED REVIEW DIFF ---\n'
set +e
diff -ruN --exclude=.git /input /work/project
rc=$?
set -e
if [ "$rc" -gt 1 ]; then exit "$rc"; fi
# Smoke-only readback window; the host removes the container after checking.
if [ "${AGENT_OS_SMOKE_HOLD:-0}" = 1 ]; then
  printf '\n--- AGENT OS SMOKE READY ---\n'
  sleep 60
fi
