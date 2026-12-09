"""Explicit local preparation for the isolated Hermes runner.

No registry downloads, credential discovery, or changes to the existing Hermes install.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import tempfile
from pathlib import Path
import runtime_manager as runtime

DIGEST=re.compile(r"sha256:[0-9a-f]{64}\Z")
MODEL=re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*:[A-Za-z0-9][A-Za-z0-9_.-]*\Z")

def manifest_path(model):
    if not MODEL.fullmatch(model):
        raise ValueError("Use an explicit standard library model:tag, for example qwen2.5-coder:3b")
    name,tag=model.split(":")
    return Path("manifests/registry.ollama.ai/library")/name/tag

def digest_file(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):
            h.update(chunk)
    return "sha256:"+h.hexdigest()

def regular(root,rel):
    path=root/rel
    if path.resolve()!=path or not path.is_file() or path.is_symlink():
        raise ValueError("Missing or nonregular model file: "+str(rel))
    return path

def copy_model(source,dest,model):
    source=Path(source).resolve()
    dest=Path(dest).absolute()
    if dest.resolve()!=dest:
        raise ValueError("Destination model store must not be a symlink")
    if dest==source or source in dest.parents or dest in source.parents:
        raise ValueError("Use a separate model store")
    rel=manifest_path(model)
    raw=regular(source,rel).read_bytes()
    if len(raw)>1_000_000:
        raise ValueError("Oversized model manifest")
    manifest=json.loads(raw)
    descriptors=[manifest["config"],*manifest["layers"]]
    if not isinstance(manifest.get('layers'),list) or not 1<=len(descriptors)<=100:
        raise ValueError("Invalid manifest descriptor count")
    dest.mkdir(mode=0o755,parents=True,exist_ok=True)
    for desc in descriptors:
        digest=desc["digest"]
        size=desc["size"]
        if not DIGEST.fullmatch(digest) or type(size) is not int or size<0:
            raise ValueError("Invalid model blob descriptor")
        blob=Path("blobs")/digest.replace(":","-")
        src=regular(source,blob)
        if src.stat().st_size!=size:
            raise ValueError("Blob size does not match manifest")
        target=dest/blob
        target.parent.mkdir(mode=0o755,parents=True,exist_ok=True)
        if target.parent.resolve()!=target.parent:
            raise ValueError("Destination blob directory is a symlink")
        if target.exists() or target.is_symlink():
            if regular(dest,blob).stat().st_size!=size or digest_file(target)!=digest:
                raise ValueError("Existing destination blob has wrong digest; not overwritten")
            continue
        fd,tmp=tempfile.mkstemp(prefix=".blob-",dir=target.parent)
        try:
            with os.fdopen(fd,"wb") as out,src.open("rb") as inp:
                shutil.copyfileobj(inp,out,1024*1024)
            if digest_file(Path(tmp))!=digest:
                raise ValueError("Copied model blob digest mismatch")
            os.chmod(tmp,0o644)
            os.replace(tmp,target)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)
    target=dest/rel
    target.parent.mkdir(mode=0o755,parents=True,exist_ok=True)
    if target.parent.resolve()!=target.parent or target.is_symlink():
        raise ValueError("Destination manifest path is a symlink")
    if target.exists():
        if not target.is_file() or target.read_bytes()!=raw:
            raise ValueError("Existing destination manifest differs; not overwritten")
    else:
        fd,tmp=tempfile.mkstemp(prefix=".manifest-",dir=target.parent)
        try:
            with os.fdopen(fd,"wb") as f:
                f.write(raw)
            os.chmod(tmp,0o644)
            os.replace(tmp,target)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)

def approved_ref(ref,repositories):
    repo,sep,digest=ref.partition("@")
    if not sep or repo not in repositories or not DIGEST.fullmatch(digest):
        raise ValueError("Use an official digest-pinned repository@sha256 reference")
    return ref

def build(hermes,ollama):
    hermes=approved_ref(hermes,("nousresearch/hermes-agent","docker.io/nousresearch/hermes-agent"))
    ollama=approved_ref(ollama,("ollama/ollama","docker.io/ollama/ollama"))
    for ref in (hermes,ollama):
        subprocess.run(["docker","image","inspect",ref],check=True,stdout=subprocess.DEVNULL,timeout=20)
    here=Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory() as tmp:
        iid=Path(tmp)/"image-id"
        subprocess.run(["docker","build","--network","none","--pull=false","--iidfile",str(iid),
                        "-f",str(here/"runtime/Dockerfile.hermes"),
                        "--build-arg","HERMES_IMAGE="+hermes,"--build-arg","OLLAMA_IMAGE="+ollama,
                        str(here/"runtime")],check=True,timeout=900)
        image=iid.read_text().strip()
    if not DIGEST.fullmatch(image):
        raise RuntimeError("Docker did not return a local immutable image ID")
    return image

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model",required=True)
    parser.add_argument("--source",type=Path,required=True,help="Explicit existing Ollama model directory")
    parser.add_argument("--hermes-image",required=True)
    parser.add_argument("--ollama-image",required=True)
    args=parser.parse_args()
    if os.environ.get("AGENT_OS_DEMO")=="1":
        parser.error("Live preparation is disabled in demo mode")
    try:
        # Validate source, image references and local image availability before copying.
        manifest_path(args.model)
        regular(args.source.resolve(),manifest_path(args.model))
        image=build(args.hermes_image,args.ollama_image)
        copy_model(args.source,runtime.STATE/"models",args.model)
        runtime.save_runtime_config(image,args.model)
    except (OSError,ValueError,RuntimeError,KeyError,subprocess.SubprocessError) as exc:
        print("BLOCKED: "+str(exc))
        return 2
    print("Prepared local Hermes runtime. Run hermes_smoke.py --run to verify.")
    return 0

if __name__=="__main__":
    raise SystemExit(main())
