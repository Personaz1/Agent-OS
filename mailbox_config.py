"""Configure a dedicated private GitHub mailbox without storing credentials."""
import argparse
import json
import os
import re
import tempfile
from pathlib import Path
import agent_mailbox as mailbox

def path():
    return Path(os.environ.get("AGENT_OS_STATE","~/.agent-os")).expanduser()/"mailbox.json"

def validate(data):
    if not isinstance(data,dict) or set(data)!={"repo","repo_id","author","return_enabled"}:
        raise ValueError("Invalid mailbox configuration")
    if not isinstance(data["repo"],str) or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+",data["repo"]):
        raise ValueError("Invalid mailbox repository")
    if any(type(data[k]) is not int or data[k]<=0 for k in ("repo_id","author")) or type(data["return_enabled"]) is not bool:
        raise ValueError("Invalid mailbox binding")
    return data

def read():
    f=path()
    if f.is_symlink() or not f.is_file() or f.stat().st_mode & 0o077:
        raise ValueError("Configure mailbox.json as a private regular file first")
    return validate(json.loads(f.read_text(encoding="utf-8")))

def inspect(repo,return_enabled=False):
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+",repo):
        raise ValueError("Invalid mailbox repository")
    owner=mailbox.gh_json("user")
    meta=mailbox.gh_json("repos/"+repo)
    if meta.get("private") is not True or meta.get("visibility")!="private" or meta.get("full_name","").lower()!=repo.lower() or meta.get("has_issues") is not True:
        raise ValueError("Dedicated private repository with issues enabled required")
    if meta.get("owner",{}).get("id")!=owner.get("id"):
        raise ValueError("Mailbox must belong to the authenticated personal account")
    # Read-only probe; it does not claim that the credential has write scope.
    mailbox.gh_json("repos/"+repo+"/issues?state=open&per_page=1")
    return validate({"repo":meta["full_name"],"repo_id":meta["id"],"author":owner["id"],"return_enabled":return_enabled})

def save(data):
    validate(data)
    f=path()
    f.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix=".mailbox-",dir=f.parent)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as out:
            json.dump(data,out,indent=2)
        os.replace(tmp,f)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

def load():
    # Saved configuration is only activated by the dedicated launcher mode.
    if os.environ.get("AGENT_OS_DEMO")=="1" or os.environ.get("AGENT_OS_MAILBOX_PROFILE")!="1":
        return False
    data=read()
    live=inspect(data["repo"],data["return_enabled"])
    if live!=data:
        raise ValueError("Mailbox identity changed; configure again explicitly")
    os.environ.update({"AGENT_OS_MAILBOX_TEST":"0","AGENT_OS_MAILBOX_REPO":data["repo"],
                       "AGENT_OS_MAILBOX_AUTHOR_ID":str(data["author"]),
                       "AGENT_OS_MAILBOX_REPO_ID":str(data["repo_id"]),
                       "AGENT_OS_MAILBOX_RETURN":"1" if data["return_enabled"] else "0"})
    return True

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo",help="Existing owner/private-repo; no repository is created")
    parser.add_argument("--allow-return",action="store_true",help="Enable explicit owner-reviewed result release")
    parser.add_argument("--check",action="store_true",help="Verify the saved binding without sending or importing tasks")
    args=parser.parse_args()
    if os.environ.get("AGENT_OS_DEMO")=="1":
        parser.error("Live mailbox setup is disabled in demo")
    try:
        if args.check:
            data=read()
            if inspect(data["repo"],data["return_enabled"])!=data:
                raise ValueError("Saved mailbox identity changed")
        else:
            if not args.repo:
                parser.error("--repo or --check required")
            data=inspect(args.repo,args.allow_return)
            print("Verified private repository: "+data["repo"])
            print("Issue reads verified; comment-write permission has NOT been tested.")
            print("Explicit result return: "+str(data["return_enabled"]))
            if input("Save this local binding [yes]? ").strip()!="yes":
                print("Cancelled")
                return 1
            save(data)
        print("PASS: private mailbox read access and repository identity verified.")
        return 0
    except Exception:
        print("BLOCKED: mailbox configuration or GitHub read access failed. Check gh authentication and repository privacy.")
        return 2

if __name__=="__main__":
    raise SystemExit(main())
