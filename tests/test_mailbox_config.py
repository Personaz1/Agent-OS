import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import mailbox_config as config
import agent_mailbox as m

class ConfigTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env=patch.dict(os.environ,{"AGENT_OS_STATE":tmp.name,"AGENT_OS_DEMO":"0","AGENT_OS_MAILBOX_PROFILE":"0"},clear=True)
        env.start()
        self.addCleanup(env.stop)
        self.meta={"id":123,"full_name":"owner/private","private":True,"visibility":"private","has_issues":True,"owner":{"id":42}}
        self.data={"repo":"owner/private","repo_id":123,"author":42,"return_enabled":True}
    def remote(self,endpoint):
        return {"user":{"id":42},"repos/owner/private":self.meta,
                "repos/owner/private/issues?state=open&per_page=1":[]}[endpoint]

    def test_setup_read_only_and_persistence(self):
        with patch.object(m,"gh_json",side_effect=self.remote) as get:
            self.assertEqual(config.inspect("owner/private",True),self.data)
            self.assertEqual(get.call_count,3)
        config.save(self.data)
        self.assertEqual(config.read(),self.data)
        self.assertEqual(config.path().stat().st_mode & 0o777,0o600)
        self.assertNotIn("token",config.path().read_text())

    def test_explicit_mode_and_pinned_identity(self):
        config.save(self.data)
        with patch.object(m,"gh_json",side_effect=self.remote) as get:
            self.assertFalse(config.load())
            get.assert_not_called()
            with patch.dict(os.environ,{"AGENT_OS_MAILBOX_PROFILE":"1"}):
                self.assertTrue(config.load())
                self.assertEqual(os.environ["AGENT_OS_MAILBOX_REPO_ID"],"123")
                self.assertEqual(os.environ["AGENT_OS_MAILBOX_RETURN"],"1")
                self.meta["id"]=999
                with self.assertRaises(ValueError):
                    config.load()

    def test_reject_public_internal_and_wrong_account(self):
        with patch.object(m,"gh_json",side_effect=self.remote):
            for visibility in ("public","internal"):
                self.meta["visibility"]=visibility
                with self.assertRaises(ValueError):
                    config.inspect("owner/private")
            self.meta["visibility"]="private"
            self.meta["owner"]["id"]=99
            with self.assertRaises(ValueError):
                config.inspect("owner/private")

    def test_demo_and_unsafe_permissions(self):
        config.save(self.data)
        with patch.dict(os.environ,{"AGENT_OS_DEMO":"1","AGENT_OS_MAILBOX_PROFILE":"1"}):
            self.assertFalse(config.load())
        config.path().chmod(0o644)
        with self.assertRaises(ValueError):
            config.read()
