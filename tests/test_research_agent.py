import json
import unittest
from research_agent import validate_call, validate_report, TOOL

class ResearchToolTests(unittest.TestCase):
    def call(self,arguments):
        return {"finish_reason":"tool_calls","message":{"tool_calls":[{"id":"call-1","type":"function","function":{"name":TOOL,"arguments":arguments}}]}}
    def test_exact_topic(self):
        choice=self.call('{"topic":"Agent orchestration"}')
        self.assertEqual(validate_call(choice,"Agent orchestration")["id"],"call-1")
    def test_reject_arbitrary_arguments(self):
        for raw in ('{"topic":"Privacy and defence"}','{"topic":"Agent orchestration","path":"/tmp"}','{"topic":"Agent orchestration","topic":"Agent orchestration"}'):
            with self.assertRaises((RuntimeError,ValueError)):
                validate_call(self.call(raw),"Agent orchestration")
    def test_report_grounded_in_ids(self):
        records=[{"id":"arxiv:example"}]
        findings=[{"id":"arxiv:example","idea":"Compare methods","limitation":"No replication"}]
        choice={"finish_reason":"stop","message":{"content":json.dumps({"findings":findings})}}
        self.assertEqual(validate_report(choice,records),findings)
        findings[0]["id"]="invented"
        choice["message"]["content"]=json.dumps({"findings":findings})
        with self.assertRaises(RuntimeError):
            validate_report(choice,records)
    def test_reject_truncation(self):
        with self.assertRaises(RuntimeError):
            validate_report({"finish_reason":"length","message":{}},[])


    def test_worker_roundtrip_isolated(self):
        import os
        import sqlite3
        import tempfile
        from pathlib import Path
        from datetime import datetime, timezone
        from unittest.mock import patch
        import httpx
        import orchestrator as q
        import research_agent as agent

        topic="Agent orchestration"
        record={"id":"arxiv:example","source":"arxiv","kind":"preprint",
                "title":"Cost-aware model routing","date":datetime.now(timezone.utc).date().isoformat(),
                "url":"https://arxiv.org/abs/example","metadata":{"abstract":"Public fixture: routing under a limited budget."},
                "evidence_status":"synthetic test fixture"}
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            with sqlite3.connect(root/"research.sqlite") as db:
                db.execute("CREATE TABLE records(payload TEXT,last_seen TEXT)")
                db.execute("INSERT INTO records VALUES(?,?)",(json.dumps(record),"2026"))
            requests=[]
            def handler(request):
                requests.append(request)
                if request.url==agent.CATALOG:
                    return httpx.Response(200,json={"data":[{"id":agent.MODEL,"isFree":True,
                        "pricing":{"prompt":"0","completion":"0"},"supported_parameters":["tools","tool_choice"]}]})
                self.assertEqual(str(request.url),q.KILO_URL)
                self.assertNotIn("authorization",request.headers)
                body=json.loads(request.content)
                self.assertEqual(body["model"],agent.MODEL)
                if len(requests)==2:
                    self.assertEqual(body["tool_choice"]["function"]["name"],agent.TOOL)
                    return httpx.Response(200,json={"usage":{"cost":0},"choices":[self.call(json.dumps({"topic":topic}))]})
                self.assertEqual(body["tool_choice"],"none")
                evidence=json.loads(body["messages"][-1]["content"])
                self.assertEqual(evidence[0]["id"],record["id"])
                self.assertEqual(body["messages"][-1]["tool_call_id"],"call-1")
                return httpx.Response(200,json={"usage":{"cost":0},"choices":[{"finish_reason":"stop",
                    "message":{"content":json.dumps({"findings":[{"id":record["id"],"idea":"Compare routing strategies","limitation":"Synthetic fixture"}]})}}]})
            client=httpx.Client(transport=httpx.MockTransport(handler),trust_env=False)
            with patch.object(q,"STATE",root),patch.object(q,"DB",root/"jobs.sqlite"), \
                 patch.dict(os.environ,{"AGENT_OS_DEMO":"0","AGENT_OS_KILO_ENABLE":"1"}), \
                 patch.object(agent.httpx,"Client",return_value=client):
                for kwargs in ({"external":False,"engine":"research"},{"external":True,"engine":"research","source":"inbox:1"}):
                    with self.assertRaises(ValueError):
                        q.enqueue("Test",topic,**kwargs)
                job=q.enqueue("Test",topic,external=True,engine="research")
                self.assertTrue(q.work_once())
                row=next(x for x in q.jobs() if x["id"]==job)
                self.assertEqual(row["state"],"review",row.get("error"))
                self.assertEqual(row["provider"],"kilo")
                report=json.loads(row["output"])
                self.assertEqual(report["findings"][0]["id"],record["id"])
                self.assertEqual(len(requests),3)
                with q.db() as db:
                    self.assertEqual(db.execute("SELECT COUNT(*) FROM attempts WHERE pool='kilo'").fetchone()[0],2)

    def test_retry_after_honors_server_and_local_floor(self):
        import httpx
        from datetime import datetime, timezone
        from free_providers import backoff_seconds
        now=datetime(2026,12,7,12,0,tzinfo=timezone.utc)
        for value,expected in (("900",900),("12",300),("Mon, 07 Dec 2026 12:20:00 GMT",1200),("invalid",300),("",300)):
            self.assertEqual(backoff_seconds(httpx.Response(429,headers={"Retry-After":value}),300,now),expected)
