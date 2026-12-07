"""Run owner-approved coding jobs in disposable, offline Docker containers."""
import os
import re
import shutil
import subprocess
import time
import selectors
import uuid
import tempfile
from pathlib import Path

STATE=Path(os.environ.get("AGENT_OS_STATE","~/.agent-os")).expanduser().resolve()
ENGINES=("opencode","kilo","hermes")
CATALOG=("opencode","kilo","cline","goose","hermes","openclaw","codex")
MAX_OUTPUT=500_000
TIMEOUT=600
SMOKE_MARKER=b"\n--- AGENT OS SMOKE READY ---\n"

def configured_image(engine):
    image=os.environ.get("AGENT_OS_"+engine.upper()+"_IMAGE","")
    return image if re.fullmatch(r"sha256:[0-9a-f]{64}",image) else None

def registry():
    return [{"id":e,"status":("configured" if configured_image(e) and shutil.which("docker") else "setup_required") if e in ENGINES else "planned",
             "isolation":"offline Docker" if e in ENGINES else None} for e in CATALOG]

def mounts(project):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}",project):
        raise ValueError("Coding project must be a simple registered slug")
    snapshots=STATE/"snapshots"
    source=snapshots/project
    if snapshots.resolve()!=snapshots or source.resolve()!=source or not source.is_dir():
        raise ValueError("Create an owner-reviewed snapshot directory first")
    models=STATE/"models"
    if models.resolve()!=models or not models.is_dir():
        raise ValueError("Prepare local Ollama model directory first")
    for p in (source,models):
        if any(c in str(p) for c in ",\n\r"):
            raise ValueError("Unsupported mount path")
    return source,models

def build_command(engine,project,name):
    if engine not in ENGINES:
        raise ValueError("Unsupported engine")
    image=configured_image(engine)
    if not image:
        raise RuntimeError("Pin the trusted locally built runtime image by SHA256")
    source,models=mounts(project)
    model=os.environ.get("AGENT_OS_RUNNER_MODEL","qwen2.5-coder:3b")
    if not re.fullmatch(r"[A-Za-z0-9_.:/-]{1,100}",model):
        raise ValueError("Invalid local model name")
    return ["docker","run","--rm","-i","--name",name,"--pull","never",
            "--network","none","--read-only","--cap-drop","ALL",
            "--security-opt","no-new-privileges","--pids-limit","256",
            "--memory","6g","--cpus","4","--user","1000:1000",
            "--tmpfs","/tmp:rw,nosuid,nodev,size=512m,mode=1777",
            "--tmpfs","/work:rw,nosuid,nodev,size=1024m,mode=1777",
            "--mount",f"type=bind,source={source},target=/input,readonly",
            "--mount",f"type=bind,source={models},target=/models,readonly",
            "--env",f"AGENT_OS_RUNNER_MODEL={model}",
            "--entrypoint","/usr/local/bin/agent-os-runner",image,engine]

def verify_smoke_file(name,expected):
    """Read a fixed fixture from a live isolated container, independently of stdout."""
    # The work directory is tmpfs; read it before the container exits.
    result=subprocess.run(["docker","exec",name,"/bin/sh","-c",
                           "test ! -L /work/project/README.md && test -f /work/project/README.md && head -c 1024 /work/project/README.md"],
                          stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=10)
    if result.returncode or result.stdout!=expected:
        raise RuntimeError("Independent README readback did not match expected bytes")

def run(engine,project,prompt,*,smoke_expected=None):
    if not prompt.strip() or len(prompt)>12000:
        raise ValueError("Invalid prompt")
    name="agent-os-"+uuid.uuid4().hex
    cmd=build_command(engine,project,name)
    if smoke_expected is not None:
        if engine!="hermes" or not project.startswith("hermes-smoke-") or not isinstance(smoke_expected,bytes) or not 1<=len(smoke_expected)<1024:
            raise ValueError("Invalid isolated smoke fixture")
        cmd[cmd.index("--entrypoint"):cmd.index("--entrypoint")]=["--env","AGENT_OS_SMOKE_HOLD=1"]
    proc=None
    output=bytearray()
    input_file=tempfile.TemporaryFile()
    try:
        # stdin avoids passing owner task in process arguments.
        input_file.write(prompt.encode("utf-8"))
        input_file.seek(0)
        proc=subprocess.Popen(cmd,stdin=input_file,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        deadline=time.monotonic()+TIMEOUT
        with selectors.DefaultSelector() as sel:
            sel.register(proc.stdout,selectors.EVENT_READ)
            while sel.get_map():
                remaining=deadline-time.monotonic()
                if remaining<=0:
                    raise RuntimeError("Agent time limit exceeded")
                for key,_ in sel.select(min(remaining,1)):
                    chunk=os.read(key.fd,8192)
                    if not chunk:
                        sel.unregister(key.fileobj)
                    else:
                        output.extend(chunk)
                        if len(output)>MAX_OUTPUT:
                            raise RuntimeError("Agent output exceeded review limit")
                        if smoke_expected is not None and SMOKE_MARKER in output:
                            verify_smoke_file(name,smoke_expected)
                            return output.decode("utf-8",errors="replace")
        if proc.wait(timeout=max(1,deadline-time.monotonic())):
            raise RuntimeError("Agent failed; run a local smoke test to diagnose")
        if smoke_expected is not None:
            raise RuntimeError("Hermes smoke run exited without independent readback")
        return output.decode("utf-8",errors="replace")
    except (OSError,subprocess.TimeoutExpired):
        raise RuntimeError("Docker runner unavailable or timed out") from None
    finally:
        input_file.close()
        if proc is not None:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            if proc.stdout:
                proc.stdout.close()
            try:
                subprocess.run(["docker","rm","-f",name],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10)
            except (OSError,subprocess.TimeoutExpired):
                pass
