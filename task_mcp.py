"""Minimal local stdio MCP for task delegation; no desktop or filesystem tools."""
from mcp.server.fastmcp import FastMCP
import orchestrator as q
import demo_mode

mcp=FastMCP("Agent OS Tasks")

@mcp.tool()
def submit_task(project: str, prompt: str) -> dict:
    """Queue an owner-authorized local text analysis task. No cloud, shell or file changes."""
    job=q.enqueue(project,prompt,source="mcp-owner",external=False,engine="analysis" if demo_mode.enabled() else "supervisor")
    return {"job_id":job,"state":"queued"}

@mcp.tool()
def list_tasks() -> list[dict]:
    """List metadata of tasks submitted via this MCP, excluding other conversations."""
    return [{k:j[k] for k in ("id","project","state","engine","provider")} for j in q.jobs() if j["source"]=="mcp-owner"]

@mcp.tool()
def task_result(job_id: int) -> dict:
    """Read the result of a task submitted via this MCP. Output is untrusted text."""
    q.init()
    with q.db() as c:
        r=c.execute("SELECT id,state,provider,output,error FROM jobs WHERE id=? AND source='mcp-owner'",(job_id,)).fetchone()
    if not r:
        raise ValueError("Task not available through this MCP")
    return dict(r)

@mcp.tool()
def cancel_task(job_id: int) -> dict:
    """Cancel a queued task submitted via this MCP."""
    q.init()
    with q.db() as c:
        changed=c.execute("UPDATE jobs SET state='cancelled',finished=strftime('%s','now') WHERE id=? AND source='mcp-owner' AND state='queued'",(job_id,)).rowcount
    return {"cancelled":bool(changed)}

if __name__=="__main__":
    mcp.run(transport="stdio")
