import os
import subprocess
import sys
import tempfile
import unittest

class IdentityTests(unittest.TestCase):
    def test_owner_context_and_routes(self):
        with tempfile.TemporaryDirectory() as state:
            env={**os.environ,"AGENT_OS_STATE":state,"AGENT_OS_DEMO":"0","AGENT_OS_KILO_ENABLE":"1","AGENT_OS_LOCAL_ENABLE":"1"}
            code=r'''
from unittest.mock import patch
from fastapi.testclient import TestClient
import agent_os as a
import identity
c=TestClient(a.app,base_url="http://127.0.0.1:8765")
h={"X-Agent-Token":a.TOKEN,"Origin":a.ORIGIN}
assert c.get("/api/identity").status_code==403
assert c.post("/api/identity/profile",headers=h,json={"text":"PRIVATE_CONTEXT_TEST"}).status_code==200
with patch("orchestrator.route_messages",return_value=("ollama","PRIVATE_REPLY_TEST")) as route:
    assert c.post("/api/chat",headers=h,json={"text":"PRIVATE_TURN_TEST"}).json()["provider"]=="ollama"
    assert "PRIVATE_CONTEXT_TEST" in str(route.call_args.args[0])
    assert route.call_args.args[1] is None
with patch("orchestrator.route_messages",return_value=("kilo","public response")) as route:
    assert c.post("/api/chat",headers=h,json={"text":"public question","cloud":True}).json()["provider"]=="kilo"
    local,cloud,prefer=route.call_args.args
    assert prefer is True
    assert "PRIVATE_TURN_TEST" in str(local)
    assert "PRIVATE_" not in str(cloud)
    assert "public question" in str(cloud)
assert len(c.get("/api/identity",headers=h).json()["history"])==2
assert c.post("/api/identity/clear",headers=h,json={}).status_code==200
assert identity.history()==[]
with patch.dict("os.environ",{"AGENT_OS_LOCAL_ENABLE":"0"}):
    with patch("orchestrator.route_messages",side_effect=AssertionError("must not send")):
        assert c.post("/api/chat",headers=h,json={"text":"private"}).status_code==422
        assert c.post("/api/jobs",headers=h,json={"project":"Test","prompt":"private"}).status_code==422
        assert c.post("/api/evolution/propose",headers=h).status_code==503
'''
            p=subprocess.run([sys.executable,"-c",code],env=env,capture_output=True,text=True,timeout=30)
            self.assertEqual(p.returncode,0,p.stdout+p.stderr)
