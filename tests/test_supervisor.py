import unittest
from unittest.mock import patch
import supervisor

class SupervisorTests(unittest.TestCase):
    @patch.dict("os.environ",{"AGENT_OS_DEMO":"0"})
    def test_five_bounded_calls(self):
        calls=[]
        def route(local,cloud,prefer):
            calls.append((local,cloud,prefer))
            return "mock","result "+str(len(calls))
        provider,out=supervisor.run({"project":"Test","prompt":"analyze","source":"owner","external":False},route)
        self.assertEqual(provider,"supervisor")
        self.assertEqual(len(calls),5)
        self.assertTrue(all(c[1] is None for c in calls))
        self.assertIn("result 5",out)
    @patch.dict("os.environ",{"AGENT_OS_DEMO":"0"})
    def test_no_client_cloud(self):
        def route(local,cloud,prefer):
            self.assertIsNone(cloud)
            self.assertFalse(prefer)
            return "mock","result"
        supervisor.run({"project":"Test","prompt":"analyze","source":"inbox:1","external":True},route)

    @patch.dict("os.environ",{"AGENT_OS_DEMO":"0"})
    def test_partial_worker_failure(self):
        import json
        def route(local,cloud,prefer):
            self.assertTrue(prefer)
            self.assertIsNotNone(cloud)
            if "Identify" in local[0]["content"] or "identify failure modes" in local[0]["content"]:
                raise RuntimeError("unavailable")
            return "mock","result"
        _,out=supervisor.run({"project":"Test","prompt":"analyze","source":"owner","external":True},route)
        self.assertIn("error",json.loads(out)["workers"]["risk"])
