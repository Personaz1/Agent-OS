"""OpenCode V2 cloud executor: official pinned image, explicit free model, text only."""
import json
import os
import shutil
import subprocess
import uuid
import time

IMAGE="ghcr.io/anomalyco/opencode@sha256:43f16071bfdb76c734c30d9b93d56cbfd6702846f821ac28ada5d2dc386ba15a"
MODEL="opencode/deepseek-v4.1-flash-free"

_readiness=(0.0,False)

def enabled():
    """Configured is not ready: require the actual daemon and pinned local image."""
    global _readiness
    if os.environ.get("AGENT_OS_OPENCODE_ENABLE")!="1" or not shutil.which("docker"):
        return False
    now=time.monotonic()
    if now<_readiness[0]:
        return _readiness[1]
    try:
        ok=subprocess.run(["docker","image","inspect",IMAGE,"--format","{{.Id}}"],
                          stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL,timeout=3).returncode==0
    except (OSError,subprocess.TimeoutExpired):
        ok=False
    _readiness=(now+30,ok)
    return ok

CONFIG={"model":MODEL,"update":"disable","snapshots":False,
        "permissions":[{"action":"*","resource":"*","effect":"deny"}],
        "policies":[{"action":"provider.use","resource":"*","effect":"deny"},
                    {"action":"provider.use","resource":"opencode","effect":"allow"},
                    *[{"action":action,"resource":"*","effect":"deny"}
                      for action in ("tool.use","mcp.use","skill.use","plugin.use","websearch.use","integration.connect")]]}

SCRIPT='''set -eu
mkdir -p "$HOME/.config/opencode" /tmp/project
printf '%s' "$AGENT_CONFIG" > "$HOME/.config/opencode/opencode.json"
cd /tmp/project
prompt="$(cat)"
exec opencode run --standalone --model "$AGENT_MODEL" --format json -- "$prompt"
'''

def request(messages):
    if not enabled():
        raise RuntimeError("OpenCode container is not enabled")
    # Only public/explicitly cloud-authorized text. No host files, sockets or credentials.
    prompt="\n\n".join(str(m["role"])+": "+str(m["content"]) for m in messages)
    if len(prompt)>24000:
        raise RuntimeError("OpenCode request too large")
    name="agent-os-opencode-"+uuid.uuid4().hex
    cmd=["docker","run","--rm","-i","--name",name,"--pull","never",
         "--network","bridge","--read-only","--cap-drop","ALL",
         "--security-opt","no-new-privileges","--pids-limit","128",
         "--memory","2g","--cpus","2","--user","1000:1000",
         "--tmpfs","/tmp:rw,nosuid,nodev,size=512m,mode=1777",
         "--env","HOME=/tmp/agent-home","--env","XDG_CONFIG_HOME=/tmp/agent-home/.config",
         "--env","XDG_CACHE_HOME=/tmp/agent-home/.cache","--env","XDG_DATA_HOME=/tmp/agent-home/.local/share",
         "--env","XDG_STATE_HOME=/tmp/agent-home/.local/state",
         "--env","AGENT_CONFIG="+json.dumps(CONFIG),"--env","AGENT_MODEL="+MODEL,
         "--entrypoint","/bin/sh",IMAGE,"-c",SCRIPT]
    try:
        p=subprocess.run(cmd,input=prompt.encode(),stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=150)
        if p.returncode:
            raise RuntimeError("OpenCode CLI failed; verify image and anonymous free-model availability")
        if len(p.stdout)>500000:
            raise RuntimeError("OpenCode output too large")
        parts=[]
        for line in p.stdout.splitlines():
            try:
                event=json.loads(line)
            except ValueError:
                continue
            if not isinstance(event,dict):
                continue
            kind=event.get("type")
            part=event.get("part") or {}
            if not isinstance(part,dict):
                continue
            if kind in ("error","tool_use"):
                raise RuntimeError("OpenCode reported an error or attempted a tool action")
            if kind=="step_finish" and (part.get("reason")=="length" or (part.get("cost") or 0)>0):
                raise RuntimeError("OpenCode reported incomplete or nonzero-cost output")
            if kind=="text" and isinstance(part.get("text"),str):
                parts.append(part["text"])
        text="\n".join(parts).strip()
        if not text:
            raise RuntimeError("OpenCode returned no final text")
        return text[:50000]
    except subprocess.TimeoutExpired:
        raise RuntimeError("OpenCode CLI timeout") from None
    except OSError:
        raise RuntimeError("OpenCode Docker runtime unavailable") from None
    finally:
        try:
            subprocess.run(["docker","rm","-f",name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10)
        except (OSError,subprocess.TimeoutExpired):
            pass
