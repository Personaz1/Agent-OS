import unittest
from unittest.mock import patch
import supervisor

class SupervisorTests(unittest.TestCase):
    @patch.dict("os.environ",{"AGENT_OS_DEMO":"0"})
    def test_three_bounded_calls(self):
        calls=[]
        def route(local,cloud,prefer):
            calls.append((local,cloud,prefer))
            return "mock","result "+str(len(calls))
        provider,out=supervisor.run({"project":"Test","prompt":"analyze","source":"owner","external":False},route)
        self.assertEqual(provider,"supervisor")
        self.assertEqual(len(calls),3)
        self.assertTrue(all(c[1] is None for c in calls))
        self.assertIn("result 3",out)
    @patch.dict("os.environ",{"AGENT_OS_DEMO":"0"})
    def test_no_client_cloud(self):
        def route(local,cloud,prefer):
            self.assertIsNone(cloud)
            self.assertFalse(prefer)
            return "mock","result"
        supervisor.run({"project":"Test","prompt":"analyze","source":"inbox:1","external":True},route)
