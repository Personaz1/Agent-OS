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
        finally:
            q.CURRENT_JOB.reset(token)

    def test_safe_failure_label(self):
        req=httpx.Request("GET","https://example.com/")
        resp=httpx.Response(429,request=req)
        self.assertEqual(q.failure_label(httpx.HTTPStatusError("secret",request=req,response=resp)),"HTTP 429")
        self.assertEqual(q.failure_label(httpx.ReadTimeout("secret")),"timeout")
