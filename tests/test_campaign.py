"""Retired integration must not be reactivated through legacy jobs or APIs."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import orchestrator as q
import campaign as c
import runtime_manager as r

class CampaignTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p=patch.object(q,"DB",Path(tmp.name)/"jobs.sqlite")
        p.start()
        self.addCleanup(p.stop)
        p=patch.dict("os.environ",{"AGENT_OS_DEMO":"0"})
        p.start()
        self.addCleanup(p.stop)
        q.init()

    def test_preview_retired(self):
        with self.assertRaisesRegex(ValueError,"retired"):
            c.preview(q,1)

    def test_approval_retired(self):
        with self.assertRaisesRegex(ValueError,"retired"):
            c.approve(q,1,"digest","image","model")

    def test_new_runtime_rejected(self):
        with self.assertRaises(ValueError):
            q.enqueue("Agent-OS","retired",engine="hermes")

    def test_legacy_job_blocked(self):
        with q.db() as db:
            db.execute("INSERT INTO jobs(project,prompt,source,external,created,engine) VALUES('Agent-OS','retired','evolution-campaign',0,1,'hermes')")
        with patch.object(r,"run",side_effect=AssertionError("must not execute")):
            self.assertTrue(q.work_once())
        self.assertEqual(q.jobs()[0]["state"],"failed")

    def test_runtime_registry_excludes_retired_engine(self):
        self.assertNotIn("hermes",r.ENGINES)
        self.assertFalse(any(x["id"]=="hermes" for x in r.registry()))
