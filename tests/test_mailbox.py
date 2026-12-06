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
