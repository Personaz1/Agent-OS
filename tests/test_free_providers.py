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


    def test_pinned_kilo_requires_live_zero_prices(self):
        for price,free,expected in (("0",True,True),("0.001",True,False),("0",False,False),(False,True,False),(None,True,False)):
            row={"id":p.KILO_FREE_MODEL,"isFree":free,"pricing":{"prompt":"0","completion":price}}
            with httpx.Client(transport=httpx.MockTransport(lambda req:httpx.Response(200,json={"data":[row]}))) as client:
                self.assertEqual(p.kilo_catalog_eligible(client),expected)
                self.assertFalse(p.kilo_catalog_eligible(client,tools=True))

    def test_kilo_rejects_unconfirmed_cost_or_nonfinal_output(self):
        data={"usage":{"cost":0},"choices":[{"finish_reason":"stop","message":{"content":"READY"}}]}
        self.assertEqual(p.kilo_final_text(data),"READY")
        for cost in (None,False,0.001,"0"):
            with self.assertRaises(RuntimeError):
                p.kilo_final_text({**data,"usage":{"cost":cost}})
        with self.assertRaises(RuntimeError):
            p.kilo_final_text({**data,"choices":[{"finish_reason":"length","message":{"content":"Partial"}}]})

    @patch.dict(os.environ,{"AGENT_OS_DEMO":"0","AGENT_OS_KILO_ENABLE":"1"})
    def test_kilo_never_posts_if_catalog_gate_fails(self):
        seen=[]
        def handler(req):
            seen.append(req.method)
            return httpx.Response(200,json={"data":[]})
        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            with patch.object(q.httpx,"Client",return_value=client),self.assertRaises(RuntimeError):
                q.route_messages([], [{"role":"user","content":"public fixture"}],True,only="kilo")
        self.assertEqual(seen,["GET"])

    @patch.dict(os.environ,{"AGENT_OS_DEMO":"0","AGENT_OS_KILO_ENABLE":"1"})
    def test_kilo_pinned_anonymous_completion(self):
        import json
        seen=[]
        def handler(req):
            seen.append(req)
            if req.method=="GET":
                return httpx.Response(200,json={"data":[{"id":p.KILO_FREE_MODEL,"isFree":True,"pricing":{"prompt":"0","completion":"0"}}]})
            self.assertNotIn("authorization",req.headers)
            self.assertEqual(json.loads(req.content)["model"],p.KILO_FREE_MODEL)
            return httpx.Response(200,json={"usage":{"cost":0},"choices":[{"finish_reason":"stop","message":{"content":"READY"}}]})
        with httpx.Client(transport=httpx.MockTransport(handler)) as client:
            with patch.object(q.httpx,"Client",return_value=client):
                self.assertEqual(q.route_messages([], [{"role":"user","content":"public fixture"}],True,only="kilo"),("kilo","READY"))
        self.assertEqual([x.method for x in seen],["GET","POST"])
