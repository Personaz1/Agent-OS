import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import orchestrator as q
import experience as e
import procedural_memory as p
import skill_discovery as d

class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for mock in (patch.object(q,"DB",Path(tmp.name)/"jobs.db"),patch.dict("os.environ",{"AGENT_OS_DEMO":"0"})):
            mock.start()
            self.addCleanup(mock.stop)

    def reviewed(self,lesson,project="Example"):
        job=q.enqueue(project,"task")
        q.claim()
        q.finish(job,"ollama","result")
        e.record(q,job,"accepted",lesson)
        return job

    def future(self):
        return {"id":999,"source":"owner","external":0,"engine":"analysis","project":"Example"}

    def test_recurring_same_project_only(self):
        a=self.reviewed("Check  units")
        self.reviewed("Check units","Other")
        self.assertEqual(d.discover(q),[])
        b=self.reviewed("Check units")
        item=d.discover(q)[0]
        self.assertEqual(item["support"],2)
        self.assertEqual([x["job_id"] for x in item["proofs"]],[a,b])
        self.assertEqual(p.library(q),[])
        result=d.approve(q,item["id"],"units")
        self.assertEqual(result["support"],2)
        self.assertEqual(d.discover(q),[])
        self.assertEqual(p.library(q)[0]["versions"][0]["supporting_jobs"],[a,b])
        self.assertIn("Check units",p.context(q,self.future()))
        self.assertEqual(e.context(q,self.future()),"")
        p.activate(q,result["id"],None)
        self.assertEqual(p.context(q,self.future()),"")
        self.assertEqual(e.context(q,self.future()),"")

    def test_stale_candidate_and_revoked_secondary_evidence(self):
        self.reviewed("Verify source")
        b=self.reviewed("Verify source")
        item=d.discover(q)[0]
        e.revoke(q,b)
        with self.assertRaises(ValueError):
            d.approve(q,item["id"],"source")
        e.record(q,b,"accepted","Verify source")
        new=d.discover(q)[0]
        self.assertNotEqual(item["id"],new["id"])
        skill=d.approve(q,new["id"],"source")
        e.revoke(q,b)
        self.assertFalse(p.library(q)[0]["usable"])
        self.assertEqual(p.context(q,self.future()),"")
        with self.assertRaises(ValueError):
            p.activate(q,skill["id"],1)

    def test_demo_and_distinct_text(self):
        self.reviewed("Do not round")
        self.reviewed("Do round")
        self.assertEqual(d.discover(q),[])
        self.reviewed("Do not round")
        item=d.discover(q)[0]
        with patch.dict("os.environ",{"AGENT_OS_DEMO":"1"}):
            self.assertEqual(d.discover(q),[])
            with self.assertRaises(ValueError):
                d.approve(q,item["id"],"rounding")
