import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import orchestrator as q
import evolution as e

class EvolutionTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p=patch.object(q,"DB",Path(tmp.name)/"jobs.db")
        p.start()
        self.addCleanup(p.stop)
        q.init()

    def test_disabled_default(self):
        with patch.dict("os.environ",{"AGENT_OS_EVOLUTION_ENABLE":"0"}):
            self.assertIsNone(e.schedule())

    def test_manual_bounded_local_proposal(self):
        job=e.schedule(manual=True)
        self.assertIsNotNone(job)
        self.assertIsNone(e.schedule(manual=True))
        r=q.jobs()[0]
        self.assertEqual(r["source"],"evolution")
        self.assertEqual(r["engine"],"analysis")
        self.assertEqual(r["external"],0)

    def test_no_client_content(self):
        q.enqueue("private","SECRET-EXAMPLE",source="inbox:1")
        e.schedule(manual=True)
        self.assertNotIn("SECRET-EXAMPLE",q.jobs()[0]["prompt"])

    def test_no_automatic_empty_queue(self):
        with patch.dict("os.environ",{"AGENT_OS_EVOLUTION_ENABLE":"1"}):
            self.assertIsNone(e.schedule())


    def test_proposal_uses_transport_metrics_only(self):
        with q.observe_provider("kilo"):
            pass
        q.enqueue("private","SECRET-EXAMPLE",source="inbox:1")
        e.schedule(manual=True)
        prompt=q.jobs()[0]["prompt"]
        self.assertIn("Observed provider transport health",prompt)
        self.assertIn("'successes': 1",prompt)
        self.assertNotIn("SECRET-EXAMPLE",prompt)
