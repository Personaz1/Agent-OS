import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import orchestrator as q
import experience as e
import procedural_memory as p
import skill_lifecycle as lifecycle

class LifecycleTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for mock in (patch.object(q,"DB",Path(tmp.name)/"jobs.db"),patch.dict("os.environ",{"AGENT_OS_DEMO":"0"})):
            mock.start()
            self.addCleanup(mock.stop)
        self.job=q.enqueue("Example","source")
        q.claim()
        q.finish(self.job,"ollama","result")
        e.record(q,self.job,"accepted","PROCEDURE")
        self.skill=p.promote(q,self.job,"check")["id"]

    def stats(self,signal,model=None):
        return [{"skill_id":self.skill,"version":1,"model":model or q.LOCAL_MODEL,
                 "signal":signal,"tasks":10,"delta_pp":-80 if signal=="negative_signal" else 80}]

    def test_no_evidence_and_explicit_review(self):
        rec=lifecycle.report(q)[0]
        self.assertEqual(rec["recommendation"],"collect_more")
        with self.assertRaises(ValueError):
            lifecycle.decide(q,self.skill,rec["fingerprint"],"disable")
        lifecycle.decide(q,self.skill,rec["fingerprint"],"acknowledge")
        self.assertTrue(p.library(q)[0]["usable"])
        self.assertEqual(lifecycle.report(q)[0]["decision"]["action"],"acknowledge")
        with self.assertRaises(ValueError):
            lifecycle.decide(q,self.skill,rec["fingerprint"],"acknowledge")

    def test_current_model_only_and_no_automatic_disable(self):
        with patch.object(lifecycle.skill_statistics,"report_in_transaction",return_value=self.stats("negative_signal","other-model")):
            self.assertEqual(lifecycle.report(q)[0]["recommendation"],"collect_more")
        with patch.object(lifecycle.skill_statistics,"report_in_transaction",return_value=self.stats("negative_signal")):
            rec=lifecycle.report(q)[0]
            self.assertEqual(rec["recommendation"],"consider_disable")
            self.assertTrue(p.library(q)[0]["usable"])
            lifecycle.decide(q,self.skill,rec["fingerprint"],"disable")
        self.assertIsNone(p.library(q)[0]["active_version"])
        self.assertEqual(lifecycle.history(q)[0]["action"],"disable")
        self.assertEqual(len(p.library(q)[0]["versions"]),1)

    def test_stale_evidence_rejected(self):
        rec=lifecycle.report(q)[0]
        with patch.object(lifecycle.skill_statistics,"report_in_transaction",return_value=self.stats("positive_signal")):
            with self.assertRaises(ValueError):
                lifecycle.decide(q,self.skill,rec["fingerprint"],"acknowledge")
            self.assertEqual(lifecycle.report(q)[0]["recommendation"],"consider_keep")

    def test_revoked_source(self):
        e.revoke(q,self.job)
        rec=lifecycle.report(q)[0]
        self.assertEqual(rec["recommendation"],"source_revoked")
        self.assertFalse(p.library(q)[0]["usable"])
        lifecycle.decide(q,self.skill,rec["fingerprint"],"disable")
        self.assertIsNone(p.library(q)[0]["active_version"])

    def test_demo_blocks(self):
        with patch.dict("os.environ",{"AGENT_OS_DEMO":"1"}):
            self.assertEqual(lifecycle.report(q),[])
            with self.assertRaises(ValueError):
                lifecycle.decide(q,self.skill,"x","disable")
