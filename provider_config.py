"""Private local API setup; never copy credentials from other agents."""
import getpass
import json
import os
import stat
import tempfile
from pathlib import Path

PROVIDERS={
    "gemini":("GEMINI_API_KEY","https://aistudio.google.com/apikey","unbilled Google AI Studio project"),
    "groq":("GROQ_API_KEY","https://console.groq.com/keys","Groq Free organization"),
    "openrouter":("OPENROUTER_API_KEY","https://openrouter.ai/keys","zero-credit-limit OpenRouter key")
}

def config_path():
    return Path(os.environ.get("AGENT_OS_STATE","~/.agent-os")).expanduser()/"provider-credentials.json"

def read():
    path=config_path()
    if not path.exists():
        return {}
    if path.is_symlink() or not path.is_file() or path.stat().st_mode & 0o077:
        raise RuntimeError("Credential file must be a private regular file (chmod 600)")
    data=json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data,dict):
        raise RuntimeError("Invalid local credentials")
    return {k:v for k,v in data.items() if k in PROVIDERS and isinstance(v,str) and v.strip()}

def load():
    if os.environ.get("AGENT_OS_DEMO")=="1":
        return
    for name,key in read().items():
        env=PROVIDERS[name][0]
        prefix="AGENT_OS_"+name.upper()
        os.environ.setdefault(env,key)
        os.environ.setdefault(prefix+"_ENABLE","1")
        if name!="openrouter":
            os.environ.setdefault(prefix+"_FREE_ACCOUNT_CONFIRMED","1")

def write(data):
    path=config_path()
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix=".credentials-",dir=path.parent)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as f:
            json.dump(data,f)
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)

def setup():
    if os.environ.get("AGENT_OS_DEMO")=="1":
        raise SystemExit("Disable demo before configuring live providers")
    data=read()
    print("Agent OS: local provider configuration. Keys remain on this computer.")
    for name,(env,url,condition) in PROVIDERS.items():
        print(f"\n{name}: {'saved' if name in data else 'not configured'}")
        print(url)
        print("Requires "+condition+". Do not enable billing.")
        choice=input("Configure [y], keep/skip [Enter], remove saved key [r]? ").strip().lower()
        if choice=="r":
            data.pop(name,None)
        elif choice=="y":
            if input("I verified the account is free-only [yes]: ").strip()!="yes":
                continue
            key=getpass.getpass("API key (hidden): ").strip()
            if key:
                data[name]=key
        write(data)
    print("Saved locally to "+str(config_path())+" (mode 600). Restart Agent OS.")

if __name__=="__main__":
    setup()
