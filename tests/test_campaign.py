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
        root=Path(tmp.name).resolve()
        self.snapshot=root/"snapshots"/"Agent-OS"
        self.snapshot.mkdir(parents=True)
        (self.snapshot/"README.md").write_text("baseline\n")
        (root/"models").mkdir()
        for obj,key,value in [(q,"DB",root/"jobs.sqlite"),(r,"STATE",root)]:
            p=patch.object(obj,key,value)
            p.start()
            self.addCleanup(p.stop)
        p=patch.dict("os.environ",{"AGENT_OS_DEMO":"0","AGENT_OS_HERMES_IMAGE":"sha256:"+"a"*64})
        p.start()
        self.addCleanup(p.stop)
        self.proposal=q.enqueue("Agent-OS","improve",source="evolution")
        q.claim()
        q.finish(self.proposal,"ollama","Improve documentation")

    def approve(self):
        return c.approve(q,**c.preview(q,self.proposal))

    def test_bound_campaign_dispatch(self):
        job=self.approve()
        with patch.object(r,"run",return_value="--- UNTRUSTED REVIEW DIFF ---\ndiff -ruN /input/README.md /work/project/README.md\n--- /input/README.md\n+++ /work/project/README.md\n@@ -1 +1 @@\n-baseline\n+improved\n") as run:
            self.assertTrue(q.work_once())
            run.assert_called_once()
            self.assertEqual(run.call_args.args[0],"hermes")
        self.assertEqual(q.jobs()[0]["state"],"review")
        self.assertIn("candidate_validated",q.jobs()[0]["output"])
        self.assertEqual(c.status(q)[0]["job_id"],job)
        with self.assertRaises(ValueError):
            self.approve()

    def test_snapshot_change_blocks_dispatch(self):
        self.approve()
        (self.snapshot/"README.md").write_text("changed")
        with patch.object(r,"run",side_effect=AssertionError("must not execute")):
            q.work_once()
        self.assertEqual(q.jobs()[0]["state"],"failed")

    def test_demo_blocks(self):
        with patch.dict("os.environ",{"AGENT_OS_DEMO":"1"}):
            with self.assertRaises(ValueError):
                self.approve()

    def test_symlink_rejected(self):
        (self.snapshot/"link").symlink_to(self.snapshot/"README.md")
        with self.assertRaises(ValueError):
            c.preview(q,self.proposal)

    def test_protected_patch_blocked(self):
        self.approve()
        with patch.object(r,"run",return_value="--- UNTRUSTED REVIEW DIFF ---\ndiff -ruN /input/SOUL.md /work/project/SOUL.md\n--- /input/SOUL.md\n+++ /work/project/SOUL.md\n@@ -1 +1 @@\n-a\n+b\n"):
            q.work_once()
        self.assertEqual(q.jobs()[0]["state"],"failed")
        self.assertIn("Candidate review blocked",q.jobs()[0]["error"])
