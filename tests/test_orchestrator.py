import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import orchestrator as o

class QueueTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.p=patch.object(o,"DB",Path(self.temp.name)/"jobs.db")
        self.p.start()
        self.addCleanup(self.p.stop)
        o.init()

    def test_claim_finish(self):
        job=o.enqueue("Demo","plan")
        self.assertEqual(o.claim()["id"],job)
        self.assertIsNone(o.claim())
        o.finish(job,"ollama","draft")
        self.assertEqual(o.jobs()[0]["state"],"review")

    def test_client_no_external(self):
        with self.assertRaises(ValueError):
            o.enqueue("Demo","client input","inbox:1",True)

    def test_cancel(self):
        job=o.enqueue("Demo","plan")
        self.assertTrue(o.cancel(job))
        self.assertIsNone(o.claim())

    def test_quota_and_cooldown(self):
        with patch.object(o,"DAILY_LIMIT",2):
            self.assertTrue(o.reserve_external())
            self.assertTrue(o.reserve_external())
            self.assertFalse(o.reserve_external())
        o.cooldown(60)
        self.assertFalse(o.reserve_external())

    def test_independent_kilo_quota(self):
        with patch.object(o,"KILO_HOURLY_LIMIT",1):
            self.assertTrue(o.reserve_kilo())
            self.assertFalse(o.reserve_kilo())
            self.assertTrue(o.reserve_external())

    @patch.dict("os.environ", {"AGENT_OS_DEMO": "0"})
    def test_coding_policy(self):
        for source, external in [("inbox:1",False),("owner",True)]:
            with self.assertRaises(ValueError):
                o.enqueue("Demo","edit",source,external,engine="opencode")
        job=o.enqueue("Demo","edit",engine="opencode")
        with patch.object(o.runtime_manager,"run",return_value="review diff") as runner:
            self.assertTrue(o.work_once())
            runner.assert_called_once_with("opencode","Demo","edit")
        self.assertEqual(o.jobs()[0]["id"],job)
        self.assertEqual(o.jobs()[0]["state"],"review")

    @patch.dict("os.environ", {"AGENT_OS_DEMO": "1"})
    def test_demo_blocks_coding(self):
        with self.assertRaises(ValueError):
            o.enqueue("Demo","edit",engine="opencode")

    def test_worker_failure(self):
        job=o.enqueue("Demo","plan")
        with patch.object(o,"run_job",side_effect=RuntimeError("free pool unavailable")):
            self.assertTrue(o.work_once())
        self.assertEqual(o.jobs()[0]["state"],"failed")

if __name__=="__main__":
    unittest.main()
