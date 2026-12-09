#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
umask 077
if [ "${1:-}" = "--demo" ]; then
  export AGENT_OS_DEMO=1
  export AGENT_OS_STATE="${AGENT_OS_DEMO_STATE:-$HOME/.agent-os-demo}"
  export AGENT_OS_EVOLUTION_ENABLE=0
  export AGENT_OS_KILO_ENABLE=0
  export AGENT_OS_OPENROUTER_ENABLE=0
elif [ "${1:-}" = "--bridge-test" ]; then
  export AGENT_OS_DEMO=0
  export AGENT_OS_KILO_ENABLE=1
  export AGENT_OS_MAILBOX_TEST=1
elif [ "${1:-}" = "--setup" ]; then
  export AGENT_OS_DEMO=0
  export AGENT_OS_KILO_ENABLE=1
elif [ "${1:-}" = "--mailbox-cloud" ]; then
  export AGENT_OS_DEMO=0
  export AGENT_OS_MAILBOX_PROFILE=1
  export AGENT_OS_MAILBOX_TEST=0
  export AGENT_OS_MAILBOX_CLOUD=1
  export AGENT_OS_ANONYMOUS_ENABLE=1
  export AGENT_OS_KILO_ENABLE=1
  echo "Mailbox cloud mode: task text may be sent to configured free API providers. No local Ollama required."
elif [ "${1:-}" = "--mailbox" ]; then
  export AGENT_OS_MAILBOX_CLOUD=0
  export AGENT_OS_DEMO=0
  export AGENT_OS_MAILBOX_PROFILE=1
  export AGENT_OS_MAILBOX_TEST=0
elif [ "${1:-}" = "--free" ]; then
  export AGENT_OS_ANONYMOUS_ENABLE=1
  export AGENT_OS_DEMO=0
  export AGENT_OS_KILO_ENABLE=1
elif [ "$#" -gt 0 ]; then
  echo 'Usage: bash start.sh [--demo|--free|--bridge-test|--setup|--mailbox|--mailbox-cloud]'; exit 2
else
  export AGENT_OS_DEMO=0
fi
if [ ! -x .venv/bin/python ]; then
  if ! command -v python3 >/dev/null; then echo "Python 3.11+ required"; exit 1; fi
  python3 -c 'import sys; assert sys.version_info >= (3,11), "Python 3.11+ required"'
  python3 -m venv .venv
fi
.venv/bin/python -c 'import sys; assert sys.version_info >= (3,11), "Python 3.11+ required"'
if [ "${1:-}" = "--mailbox-cloud" ] && .venv/bin/python -c 'import fastapi, httpx, uvicorn' >/dev/null 2>&1; then
  exec .venv/bin/python launch.py
fi
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v
if [ "${1:-}" = "--setup" ]; then
  .venv/bin/python provider_config.py
fi
exec .venv/bin/python launch.py
