"""Bounded improvement proposals. Never execute or install model-generated code."""
import os
import time
import orchestrator as q

INTERVAL=86400
PROJECT="Agent-OS"
SOURCE="evolution"

def schedule(now=None, manual=False):
    """Atomic one-proposal-per-day gate; default disabled for automatic calls."""
    if not manual and os.environ.get("AGENT_OS_EVOLUTION_ENABLE")!="1":
        return None
    now=time.time() if now is None else now
    q.init()
    with q.db() as c:
        c.execute("BEGIN IMMEDIATE")
        if c.execute("SELECT 1 FROM jobs WHERE source=? AND (created>? OR state IN ('queued','running'))",(SOURCE,now-INTERVAL)).fetchone():
            return None
        # Aggregate operational outcomes only; never read customer prompts or outputs.
        counts={r[0]:r[1] for r in c.execute("SELECT state,count(*) FROM jobs WHERE source='owner' AND created>? GROUP BY state",(now-7*INTERVAL,))}
        if not manual and not counts:
            return None
        prompt=("Propose one small maintainability, reliability, or usability improvement to Agent OS. "
                "Architecture: SQLite queue, local FastAPI dashboard, free-only inference routing, offline Docker runners, owner-approved MCP. "
                "Recent owner job state counts: "+str(counts)+". "
                "Separate evidence from hypotheses. Include acceptance criteria, tests, and rollback. "
                "Do not propose widening permissions, bypassing approvals, acquiring credentials or modifying the running control plane. "
                "This is a proposal only; you do not have the source tree.")
        return c.execute("INSERT INTO jobs(project,prompt,source,external,created,engine) VALUES(?,?,?,0,?,'analysis')",(PROJECT,prompt,SOURCE,now)).lastrowid

def status():
    q.init()
    with q.db() as c:
        r=c.execute("SELECT id,state,created FROM jobs WHERE source=? ORDER BY id DESC LIMIT 1",(SOURCE,)).fetchone()
    return {"automatic":os.environ.get("AGENT_OS_EVOLUTION_ENABLE")=="1","interval_seconds":INTERVAL,"last":dict(r) if r else None,"mode":"local proposals only; owner review required"}
