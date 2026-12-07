import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import httpx
import orchestrator as q

class ProgressTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p=patch.object(q,"DB",Path(tmp.name)/"jobs.db")
        p.start()
        self.addCleanup(p.stop)

    def test_interruption_retry(self):
        job=q.enqueue("Example","check")
        q.claim()
        q.recover_interrupted()
        self.assertEqual(q.jobs()[0]["state"],"failed")
        self.assertTrue(q.retry(job))
        self.assertFalse(q.retry(job))
        self.assertEqual(q.jobs()[0]["state"],"queued")

    def test_progress_recorded(self):
        job=q.enqueue("Example","check")
        q.claim()
        token=q.CURRENT_JOB.set(job)
        try:
            q.progress("safe diagnostic")
            self.assertEqual(q.jobs()[0]["progress"],"safe diagnostic")
            self.assertIsNotNone(q.jobs()[0]["updated"])
            q.progress("next event")
            self.assertEqual([x["message"] for x in q.events(job)],["safe diagnostic","next event"])
        finally:
            q.CURRENT_JOB.reset(token)

    def test_safe_failure_label(self):
        req=httpx.Request("GET","https://example.com/")
        resp=httpx.Response(429,request=req)
        self.assertEqual(q.failure_label(httpx.HTTPStatusError("secret",request=req,response=resp)),"HTTP 429")
        self.assertEqual(q.failure_label(httpx.ReadTimeout("secret")),"timeout")


    def test_observed_health_sanitizes_errors(self):
        q.init()
        with q.observe_provider("kilo"):
            pass
        with self.assertRaises(httpx.ReadTimeout):
            with q.observe_provider("kilo"):
                raise httpx.ReadTimeout("confidential diagnostic")
        health=q.provider_health("kilo")
        self.assertEqual(health["calls"],2)
        self.assertEqual(health["successes"],1)
        self.assertEqual(health["last"]["outcome"],"timeout")
        self.assertNotIn("confidential",str(health))
        self.assertIsNotNone(health["mean_seconds"])
