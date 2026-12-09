"""Opt-in Hermes smoke test. Never downloads images, models or credentials."""
import argparse
import os
import secrets
import shutil
import subprocess
import tempfile
from pathlib import Path
import runtime_manager as runtime

def check():
    problems=[]
    if not shutil.which("docker"):
        problems.append("Docker CLI not installed")
    else:
        try:
            subprocess.run(["docker","info","--format","{{.ServerVersion}}"],
                           check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10)
        except (OSError,subprocess.SubprocessError):
            problems.append("Docker daemon unavailable")
    image=runtime.configured_image("hermes")
    if not image:
        problems.append("Set AGENT_OS_HERMES_IMAGE to the reviewed local sha256 image ID")
    elif not problems:
        try:
            subprocess.run(["docker","image","inspect","--format","{{.Id}}",image],
                           check=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10)
        except (OSError,subprocess.SubprocessError):
            problems.append("Pinned Hermes image not present locally")
    models=runtime.STATE/"models"
    if models.resolve()!=models or not (models/"manifests").is_dir():
        problems.append("Prepare an owner-reviewed local Ollama model directory at "+str(models))
    return problems

def smoke():
    snapshots=runtime.STATE/"snapshots"
    snapshots.mkdir(mode=0o700,parents=True,exist_ok=True)
    if snapshots.resolve()!=snapshots:
        raise RuntimeError("Snapshot root is a symlink")
    with tempfile.TemporaryDirectory(prefix="hermes-smoke-",dir=snapshots) as path:
        root=Path(path)
        root.chmod(0o755)
        baseline=b"# Hermes smoke test\n"
        (root/"README.md").write_bytes(baseline)
        (root/"README.md").chmod(0o644)
        token=secrets.token_hex(8)
        expected=baseline+("Verified "+token+"\n").encode()
        prompt=("Use a file tool to edit README.md in /work/project. "
                "Preserve the existing line and append exactly the following line followed by a newline: "
                "Verified "+token+". Do not touch any other file, use network, or only describe the edit.")
        print("Running isolated Hermes file-edit test; no credentials or host project are mounted.",flush=True)
        runtime.run("hermes",root.name,prompt,smoke_expected=expected)
        if (root/"README.md").read_bytes()!=baseline:
            raise RuntimeError("Read-only baseline changed")
        print("PASS: independent container file readback matched the challenge; baseline unchanged.")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--run",action="store_true",help="Actually execute the reviewed local image")
    args=parser.parse_args()
    problems=check()
    if problems:
        for problem in problems:
            print("BLOCKED: "+problem)
        return 2
    print("Preflight passed: Docker, pinned image, model directory present. Model compatibility not yet verified.")
    if not args.run:
        print("Use --run to execute the isolated test.")
        return 0
    try:
        smoke()
    except (OSError,RuntimeError,ValueError) as exc:
        print("FAIL: "+str(exc))
        return 1
    return 0

if __name__=="__main__":
    raise SystemExit(main())
