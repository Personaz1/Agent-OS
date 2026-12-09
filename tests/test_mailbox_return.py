import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch,Mock
import agent_mailbox as m
import mailbox_return as r
import orchestrator as q

class PrivateReturnTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for mock in (patch.object(q,"DB",Path(tmp.name)/"jobs.db"),
                     patch.dict(os.environ,{"AGENT_OS_DEMO":"0","AGENT_OS_MAILBOX_TEST":"0",
                     "AGENT_OS_MAILBOX_RETURN":"1","AGENT_OS_MAILBOX_REPO":"owner/mailbox",
                     "AGENT_OS_MAILBOX_AUTHOR_ID":"123"})):
            mock.start()
            self.addCleanup(mock.stop)
        self.repo={"id":1234,"full_name":"owner/mailbox","private":True,"visibility":"private"}
        self.issue={"id":5678,"number":1,"title":"[Agent OS] Test","body":"Local task","state":"open","user":{"id":123}}
        self.job=m.import_issue("owner/mailbox",self.issue,metadata=self.repo)
        q.claim()
        q.finish(self.job,"ollama","Result with @example and ~~~\nNo external tools")

    def remote(self,endpoint):
        return {"user":{"id":123},"repos/owner/mailbox":self.repo,
                "repos/owner/mailbox/issues/1":self.issue}[endpoint]

    def test_preview_and_publish(self):
        with patch.object(m,"gh_json",side_effect=self.remote):
            item=r.preview(self.job)
            self.assertEqual(item["repo"],"owner/mailbox")
            self.assertIn("~~~~text\n",item["body"])
            with patch.object(r.subprocess,"run",side_effect=[Mock(stdout=""),Mock(stdout=json.dumps({"id":88,"body":item["body"],"user":{"id":123}}))]) as run:
                self.assertEqual(r.publish(self.job,item["fingerprint"])["comment_id"],88)
                self.assertEqual(run.call_count,2)
                self.assertEqual(json.loads(run.call_args.kwargs["input"])["body"],item["body"])
            with self.assertRaises(ValueError):
                r.publish(self.job,item["fingerprint"])
        self.assertEqual(r.status()["sent"][0]["comment_id"],88)

    def test_public_or_changed_issue_blocks(self):
        item=r.local_preview(self.job)
        with patch.object(m,"gh_json",side_effect=self.remote),patch.object(r.subprocess,"run") as run:
            self.repo["private"]=False
            with self.assertRaises(PermissionError):
                r.publish(self.job,item["fingerprint"])
            self.repo["private"]=True
            self.issue["body"]="Changed"
            with self.assertRaises(PermissionError):
                r.publish(self.job,item["fingerprint"])
            self.issue["body"]="Local task"
            self.repo["id"]=999
            with self.assertRaises(PermissionError):
                r.publish(self.job,item["fingerprint"])
            run.assert_not_called()

    def test_reconcile_preexisting_comment(self):
        item=r.local_preview(self.job)
        with patch.object(m,"gh_json",side_effect=self.remote),patch.object(r.subprocess,"run",return_value=Mock(stdout=json.dumps({"id":88,"body":item["body"],"user_id":123}))) as run:
            self.assertTrue(r.publish(self.job,item["fingerprint"])["reconciled"])
            self.assertEqual(run.call_count,1)

    def test_opt_in_and_stale_preview(self):
        item=r.local_preview(self.job)
        with patch.dict(os.environ,{"AGENT_OS_MAILBOX_RETURN":"0"}):
            with self.assertRaises(ValueError):
                r.local_preview(self.job)
        with q.db() as c:
            c.execute("UPDATE jobs SET output='Changed result' WHERE id=?",(self.job,))
        with patch.object(m,"gh_json") as remote:
            with self.assertRaises(ValueError):
                r.publish(self.job,item["fingerprint"])
            remote.assert_not_called()

    def test_unbound_old_and_public_jobs_blocked(self):
        with q.db() as c:
            c.execute("DELETE FROM mailbox_bindings WHERE job_id=?",(self.job,))
        with self.assertRaises(ValueError):
            r.local_preview(self.job)
        with patch.dict(os.environ,{"AGENT_OS_MAILBOX_TEST":"1"}):
            self.assertFalse(r.enabled())
        with patch.dict(os.environ,{"AGENT_OS_DEMO":"1"}):
            self.assertFalse(r.enabled())
