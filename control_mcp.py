"""Owner-operated local MCP bridge. Run using stdio; never expose publicly."""
import os, json, shutil, subprocess, tempfile, time
from pathlib import Path
from mcp.server.fastmcp import FastMCP, Image

mcp=FastMCP("Agent OS")
ROOT=Path(os.environ.get("AGENT_OS_WORKSPACE","~/AgentOSWorkspace")).expanduser().resolve()
STATE=Path(os.environ.get("AGENT_OS_STATE","~/.agent-os")).expanduser()
STATE.mkdir(mode=0o700,parents=True,exist_ok=True)

def audit(action, detail, result):
    with (STATE/"control-audit.jsonl").open("a",encoding="utf-8") as f:
        f.write(json.dumps({"time":time.time(),"action":action,"detail":detail,"result":result})+"\n")

def command(args,timeout=15):
    p=subprocess.run(args,stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=timeout,check=False)
    return {"exit_code":p.returncode,"stdout":p.stdout[:20000],"stderr":p.stderr[:2000]}

def approved(description):
    if os.environ.get("AGENT_OS_DESKTOP")!="1":
        raise PermissionError("Desktop tools disabled; owner must enable AGENT_OS_DESKTOP=1")
    if not shutil.which("osascript"):
        raise RuntimeError("Native macOS approval required")
    # Pass action as an argument, not interpolated AppleScript source.
    p=subprocess.run(["osascript","-e",'on run argv\n display dialog (item 1 of argv) with title "Agent OS" buttons {"Deny", "Allow once"} default button "Deny" cancel button "Deny" giving up after 30\n return button returned of result\nend run',description],capture_output=True,text=True,timeout=40)
    if p.returncode!=0 or p.stdout.strip()!="Allow once":
        raise PermissionError("Owner denied or approval timed out")

def scoped(rel):
    p=(ROOT/rel).resolve()
    if not p.is_relative_to(ROOT):
        raise PermissionError("Outside configured workspace")
    # Prevent accidental credential access via common sensitive paths.
    if any(part.startswith(".") or part.lower() in {"secrets","credentials","id_rsa","id_ed25519","private.key"} for part in p.relative_to(ROOT).parts):
        raise PermissionError("Sensitive or hidden path")
    return p

@mcp.tool()
def workspace_list(relative_path: str=".") -> list[str]:
    """List visible files inside the owner-configured workspace."""
    p=scoped(relative_path)
    return sorted(x.name for x in p.iterdir() if not x.name.startswith("."))[:200]

@mcp.tool()
def workspace_read(relative_path: str) -> str:
    """Read a small UTF-8 project file inside the configured workspace."""
    p=scoped(relative_path)
    if not p.is_file() or p.stat().st_size>100_000:
        raise ValueError("Not a small regular file")
    audit("read",relative_path,"ok")
    return p.read_text(encoding="utf-8")

@mcp.tool()
def desktop_screenshot() -> Image:
    """Capture the owner's macOS screen after per-call native approval."""
    approved("Allow one screenshot of your current desktop? Close confidential windows first.")
    with tempfile.TemporaryDirectory() as d:
        path=Path(d)/"screen.png"
        subprocess.run(["screencapture","-x","-t","png",str(path)],check=True,timeout=15)
        audit("screenshot","desktop","ok")
        return Image(data=path.read_bytes(),format="png")

@mcp.tool()
def desktop_click(x: int,y: int) -> str:
    """One mouse click at screen coordinates; requires native confirmation."""
    if not (0<=x<=10000 and 0<=y<=10000):
        raise ValueError("Invalid coordinates")
    exe=shutil.which("cliclick")
    if not exe:
        raise RuntimeError("Install cliclick; macOS Accessibility permission needed")
    approved(f"Allow one mouse click at screen coordinates ({x}, {y})?")
    # Owner can switch focus during approval; no unattended sequences.
    subprocess.run([exe,f"c:{x},{y}"],check=True,timeout=5)
    audit("click",f"{x},{y}","ok")
    return "Clicked once"

@mcp.tool()
def system_status() -> dict:
    """Read basic local system diagnostics without elevated privileges."""
    return {"uptime":command(["uptime"]),"disk":command(["df","-h",str(Path.home())])}

@mcp.tool()
def server_diagnostics(alias: str, action: str) -> dict:
    """Run a fixed diagnostic on an owner-configured SSH alias."""
    aliases=set(os.environ.get("AGENT_OS_SSH_ALIASES","").split(","))
    allowed={"uptime":"uptime","disk":"df -h","containers":"docker ps --format '{{.Names}} {{.Status}}'"}
    if not alias or alias.startswith("-") or alias not in aliases or action not in allowed:
        raise PermissionError("SSH alias or action not configured")
    result=command(["ssh","-o","BatchMode=yes","-o","StrictHostKeyChecking=yes","-o","ConnectTimeout=5","--",alias,allowed[action]],timeout=20)
    audit("ssh",f"{alias}:{action}",str(result["exit_code"]))
    return result

if __name__=="__main__":
    mcp.run(transport="stdio")
