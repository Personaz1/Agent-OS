import os
import tempfile
import unittest
from unittest.mock import patch
import provider_config as c

class ConfigTests(unittest.TestCase):
    def test_private_store(self):
        with tempfile.TemporaryDirectory() as root, patch.dict(os.environ,{"AGENT_OS_STATE":root,"AGENT_OS_DEMO":"0"},clear=True):
            c.write({"gemini":"dummy"})
            self.assertEqual(c.config_path().stat().st_mode & 0o777,0o600)
            c.load()
            self.assertEqual(os.environ["GEMINI_API_KEY"],"dummy")
            self.assertEqual(os.environ["AGENT_OS_GEMINI_FREE_ACCOUNT_CONFIRMED"],"1")
            c.config_path().chmod(0o644)
            with self.assertRaises(RuntimeError):
                c.read()

    def test_demo_ignores_saved_keys(self):
        with tempfile.TemporaryDirectory() as root, patch.dict(os.environ,{"AGENT_OS_STATE":root,"AGENT_OS_DEMO":"1"},clear=True):
            c.write({"groq":"dummy"})
            c.load()
            self.assertNotIn("GROQ_API_KEY",os.environ)
