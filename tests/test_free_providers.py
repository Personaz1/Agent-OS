import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import httpx
import orchestrator as q
import free_providers as p

class FreeProviderTests(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        db=patch.object(q,"DB",Path(temp.name)/"jobs.sqlite")
        db.start()
        self.addCleanup(db.stop)
        q.init()

    def test_requires_free_account_confirmation(self):
        with patch.dict(os.environ,{"AGENT_OS_GEMINI_ENABLE":"1","GEMINI_API_KEY":"fake","AGENT_OS_GEMINI_FREE_ACCOUNT_CONFIRMED":"0"}):
            self.assertFalse(p.enabled("gemini"))
            with self.assertRaises(RuntimeError):
                p.request(q,None,"gemini",[])

    @patch.dict(os.environ,{"AGENT_OS_GROQ_ENABLE":"1","AGENT_OS_GROQ_FREE_ACCOUNT_CONFIRMED":"1","GROQ_API_KEY":"fake"})
    def test_real_request_contract_and_cooldown(self):
        seen=[]
        def handler(req):
            seen.append(req)
            if len(seen)==1:
                return httpx.Response(200,json={"choices":[{"message":{"content":"READY"}}]})
            return httpx.Response(429)
        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            self.assertEqual(p.request(q,client,"groq",[]),("groq","READY"))
            self.assertEqual(str(seen[0].url),p.SPECS["groq"][0])
            self.assertEqual(seen[0].headers["Authorization"],"Bearer fake")
            with self.assertRaises(httpx.HTTPStatusError):
                p.request(q,client,"groq",[])
            with self.assertRaises(RuntimeError):
                p.request(q,client,"groq",[])
        self.assertEqual(len(seen),2)

    def test_quota_is_independent(self):
        with patch.dict(p.SPECS,{"gemini":("https://example.invalid","model","GEMINI_API_KEY",1,1)}):
            self.assertTrue(p.reserve(q,"gemini"))
            self.assertFalse(p.reserve(q,"gemini"))
            self.assertTrue(p.reserve(q,"groq"))

    @patch.dict(os.environ,{"AGENT_OS_DEMO":"0","AGENT_OS_KILO_ENABLE":"0","AGENT_OS_OPENROUTER_ENABLE":"0","AGENT_OS_GEMINI_ENABLE":"1","AGENT_OS_GEMINI_FREE_ACCOUNT_CONFIRMED":"1","GEMINI_API_KEY":"fake"})
    def test_local_only_never_uses_cloud(self):
        def handler(req):
            self.assertEqual(req.url.host,"127.0.0.1")
            return httpx.Response(503)
        client=httpx.Client(transport=httpx.MockTransport(handler))
        with patch.object(q.httpx,"Client",return_value=client), self.assertRaises(RuntimeError):
            q.route_messages([{"role":"user","content":"private"}])
