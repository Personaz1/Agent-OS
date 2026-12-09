import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import agent_mailbox as m
import orchestrator as q

class MailboxTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p=patch.object(q,"DB",Path(tmp.name)/"jobs.db")
        p.start()
        self.addCleanup(p.stop)
        p=patch.dict(os.environ,{"AGENT_OS_DEMO":"0","AGENT_OS_MAILBOX_TEST":"1"})
        p.start()
        self.addCleanup(p.stop)
        self.issue={"number":2,"title":m.TEST_TITLE,"body":m.TEST_BODY,"state":"open","user":{"id":m.TEST_AUTHOR}}

    def test_exact_public_task_once(self):
        self.assertIsNotNone(m.import_issue(m.TEST_REPO,self.issue,True))
        self.assertIsNone(m.import_issue(m.TEST_REPO,self.issue,True))
        self.assertEqual(q.jobs()[0]["external"],1)

    def test_reject_modified_or_wrong_author(self):
        self.assertIsNone(m.import_issue(m.TEST_REPO,{**self.issue,"body":"changed"},True))
        self.assertIsNone(m.import_issue(m.TEST_REPO,{**self.issue,"user":{"id":1}},True))

    def test_demo_disabled(self):
        with patch.dict(os.environ,{"AGENT_OS_DEMO":"1"}):
            self.assertIsNone(m.import_issue(m.TEST_REPO,self.issue,True))


    def test_receipt_requires_opt_in_and_actual_result(self):
        from unittest.mock import Mock
        job=m.import_issue(m.TEST_REPO,self.issue,True)
        q.claim()
        q.finish(job,"kilo","arbitrary private output must not leave host")
        with patch.dict(os.environ,{"AGENT_OS_MAILBOX_RECEIPT":"0"}):
            self.assertFalse(m.receipt_ready())
        with patch.dict(os.environ,{"AGENT_OS_MAILBOX_RECEIPT":"1"}):
            self.assertTrue(m.receipt_ready())
            user={"id":m.TEST_AUTHOR}
            with patch.object(m,"gh_json",side_effect=[user,self.issue]), patch.object(m.subprocess,"run",return_value=Mock(stdout="")) as run:
                self.assertTrue(m.publish_test_receipt())
                self.assertEqual(run.call_count,2)
                payload=run.call_args.kwargs["input"]
                self.assertNotIn("arbitrary private output",payload)
                self.assertIn(m.RECEIPT,payload)
            with patch.object(m,"gh_json",side_effect=AssertionError("duplicate")):
                self.assertFalse(m.publish_test_receipt())

    def test_receipt_rejects_wrong_authorized_account(self):
        job=m.import_issue(m.TEST_REPO,self.issue,True)
        q.claim()
        q.finish(job,"kilo","ok")
        with patch.dict(os.environ,{"AGENT_OS_MAILBOX_RECEIPT":"1"}),patch.object(m,"gh_json",return_value={"id":1}),patch.object(m.subprocess,"run",side_effect=AssertionError("must not publish")):
            with self.assertRaises(PermissionError):
                m.publish_test_receipt()
