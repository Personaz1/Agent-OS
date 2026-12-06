"""Offline end-to-end owner dashboard and worker smoke test."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

class DemoFlowTests(unittest.TestCase):
    def test_isolated_http_and_worker(self):
        with tempfile.TemporaryDirectory() as state:
            env={**os.environ,"AGENT_OS_STATE":state,"AGENT_OS_DEMO":"1",
                 "AGENT_OS_EVOLUTION_ENABLE":"0"}
            code=r'''
from fastapi.testclient import TestClient
from unittest.mock import patch
import agent_os as a
import orchestrator as q
c=TestClient(a.app,base_url="http://127.0.0.1:8765")
headers={"X-Agent-Token":a.TOKEN,"Origin":a.ORIGIN}
assert c.get("/").status_code==200
assert c.get("/api/state").status_code==403
assert c.get("/api/state",headers=headers).json()["demo"] is True
assert c.post("/api/intake",headers=headers,json={"channel":"manual","sender":"test","body":"Fix form"}).status_code==403
assert c.post("/api/contacts",headers=headers,json={"channel":"manual","sender":"test","project":"Example"}).status_code==200
inbox=c.post("/api/intake",headers=headers,json={"channel":"manual","sender":"test","body":"Fix form"}).json()["id"]
with patch("httpx.Client",side_effect=AssertionError("network disabled")), patch("httpx.AsyncClient",side_effect=AssertionError("network disabled")), patch("runtime_manager.run",side_effect=AssertionError("runtime disabled")):
    assert "DEMO" in c.post(f"/api/inbox/{inbox}/draft",headers=headers).json()["reply"]
    job=c.post(f"/api/inbox/{inbox}/job",headers=headers).json()["id"]
    assert q.work_once()
    state=c.get("/api/state",headers=headers).json()
    item=next(x for x in state["jobs"] if x["id"]==job)
    assert item["state"]=="review" and item["provider"]=="demo" and "DEMO" in item["output"]
    assert c.post("/api/jobs",headers=headers,json={"project":"Example","prompt":"edit","engine":"opencode"}).status_code==422
    assert c.post("/api/jobs",headers=headers,json={"project":"Example","prompt":"external","external":True}).status_code==422
    assert c.post("/api/evolution/propose",headers=headers).status_code==200
    assert q.work_once()
    assert c.post("/api/evolution/propose",headers=headers).status_code==409
'''
            p=subprocess.run([sys.executable,"-c",code],env=env,capture_output=True,text=True,timeout=30)
            self.assertEqual(p.returncode,0,p.stdout+p.stderr)
