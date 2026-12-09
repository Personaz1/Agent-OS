import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import orchestrator as q
import experience as e
import procedural_memory as p
import skill_evaluation as v

class EvaluationTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for mock in (patch.object(q,"DB",Path(tmp.name)/"jobs.db"),patch.dict("os.environ",{"AGENT_OS_DEMO":"0"})):
            mock.start()
            self.addCleanup(mock.stop)
        self.source=q.enqueue("Example","source")
        q.claim()
        q.finish(self.source,"ollama","result")
        e.record(q,self.source,"accepted","PROCEDURE")
        self.skill=p.promote(q,self.source,"check")

    def submit(self):
        return v.submit(q,self.skill["id"],1,"test question","EXPECTED")

    def test_paired_evaluation(self):
        job=self.submit()
        def route(messages,cloud,prefer,only):
            self.assertIsNone(cloud)
            self.assertFalse(prefer)
            self.assertEqual(only,"ollama")
            self.assertNotIn("EXPECTED",str(messages))
            return "ollama","EXPECTED" if "PROCEDURE" in str(messages) else "wrong"
        with patch.object(q,"route_messages",side_effect=route) as model:
            self.assertTrue(q.work_once())
            self.assertEqual(model.call_count,2)
        row=q.jobs()[0]
        self.assertEqual(row["id"],job)
        self.assertEqual(row["state"],"review")
        result=json.loads(row["output"])
        self.assertEqual(result["delta"],1)
        self.assertFalse(result["results"]["baseline"]["match"])
        self.assertTrue(result["results"]["with_skill"]["match"])
        self.assertTrue(p.library(q)[0]["usable"])

    def test_revocation_blocks_calls(self):
        self.submit()
        e.revoke(q,self.source)
        with patch.object(q,"route_messages",side_effect=AssertionError("must not call")) as model:
            q.work_once()
            model.assert_not_called()
        self.assertEqual(q.jobs()[0]["state"],"failed")

    def test_pending_and_budget(self):
        for i in range(v.DAILY_LIMIT):
            job=self.submit()
            with self.assertRaises(ValueError):
                self.submit()
            q.cancel(job)
        with self.assertRaises(ValueError):
            self.submit()

    def test_demo_blocks(self):
        with patch.dict("os.environ",{"AGENT_OS_DEMO":"1"}):
            with self.assertRaises(ValueError):
                self.submit()
