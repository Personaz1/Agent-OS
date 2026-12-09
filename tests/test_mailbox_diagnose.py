import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import agent_mailbox as m
import mailbox_config as config
import mailbox_diagnose as d
import mailbox_return as r
import orchestrator as q

class DiagnoseTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for mock in (patch.object(q,"DB",Path(tmp.name)/"jobs.db"),
                     patch.dict(os.environ,{"AGENT_OS_DEMO":"0","AGENT_OS_MAILBOX_TEST":"0",
                     "AGENT_OS_MAILBOX_REPO":"owner/mailbox","AGENT_OS_MAILBOX_AUTHOR_ID":"123",
                     "AGENT_OS_MAILBOX_REPO_ID":"1234","AGENT_OS_MAILBOX_RETURN":"1",
                     "AGENT_OS_STATE":tmp.name})):
            mock.start()
            self.addCleanup(mock.stop)
        self.data={"repo":"owner/mailbox","repo_id":1234,"author":123,"return_enabled":True}
        config.save(self.data)
        self.repo={"id":1234,"full_name":"owner/mailbox","private":True,"visibility":"private","has_issues":True,"owner":{"id":123}}
        self.issue={"id":5678,"number":1,"title":"[Agent OS] Test","body":"Local task","state":"open","user":{"id":123}}
        self.comment={}
        mock=patch.object(m,"gh_json",side_effect=self.remote)
        mock.start()
        self.addCleanup(mock.stop)
    def remote(self,endpoint):
        return {"user":{"id":123},"repos/owner/mailbox":self.repo,
                "repos/owner/mailbox/issues?state=open&per_page=1":[],
                "repos/owner/mailbox/issues/1":self.issue,
                "repos/owner/mailbox/issues/comments/88":self.comment}[endpoint]

    def stage(self):
        return d.diagnose(1)["stage"]

    def complete(self):
        job=m.import_issue("owner/mailbox",self.issue,metadata=self.repo)
        q.claim()
        q.finish(job,"ollama","Private synthetic result")
        return job

    def test_import_and_execution(self):
        self.assertEqual(self.stage(),"awaiting_import")
        self.assertFalse(q.DB.exists())
        job=m.import_issue("owner/mailbox",self.issue,metadata=self.repo)
        self.assertEqual(self.stage(),"local_queued")
        q.claim()
        self.assertEqual(self.stage(),"local_running")
        q.finish(job,"ollama","Private synthetic result")
        self.assertEqual(self.stage(),"awaiting_owner_release")

    def test_verified_remote_comment_and_tampering(self):
        job=self.complete()
        item=r.local_preview(job)
        with q.db() as c:
            c.execute("INSERT INTO private_mailbox_deliveries VALUES(?,?,?,?)",(job,item["fingerprint"],88,1))
        self.comment={"id":88,"user":{"id":123},"body":item["body"],
                      "issue_url":"https://api.github.com/repos/owner/mailbox/issues/1"}
        self.assertEqual(d.diagnose(1),{"stage":"round_trip_verified","comment_id":88})
        self.comment["body"]+="altered"
        self.assertEqual(self.stage(),"remote_receipt_mismatch")

    def test_changed_request(self):
        self.complete()
        self.issue["body"]="Altered request"
        self.assertEqual(self.stage(),"request_changed")

    def test_disabled_return_and_demo(self):
        self.complete()
        config.save({**self.data,"return_enabled":False})
        self.assertEqual(self.stage(),"return_disabled")
        with patch.dict(os.environ,{"AGENT_OS_DEMO":"1"}):
            self.assertEqual(self.stage(),"demo_disabled")
