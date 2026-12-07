import json
import unittest
from research_agent import validate_call, validate_report, TOOL

class ResearchToolTests(unittest.TestCase):
    def call(self,arguments):
        return {"finish_reason":"tool_calls","message":{"tool_calls":[{"id":"call-1","type":"function","function":{"name":TOOL,"arguments":arguments}}]}}
    def test_exact_topic(self):
        choice=self.call('{"topic":"Agent orchestration"}')
        self.assertEqual(validate_call(choice,"Agent orchestration")["id"],"call-1")
    def test_reject_arbitrary_arguments(self):
        for raw in ('{"topic":"Privacy and defence"}','{"topic":"Agent orchestration","path":"/tmp"}','{"topic":"Agent orchestration","topic":"Agent orchestration"}'):
            with self.assertRaises((RuntimeError,ValueError)):
                validate_call(self.call(raw),"Agent orchestration")
    def test_report_grounded_in_ids(self):
        records=[{"id":"arxiv:example"}]
        findings=[{"id":"arxiv:example","idea":"Compare methods","limitation":"No replication"}]
        choice={"finish_reason":"stop","message":{"content":json.dumps({"findings":findings})}}
        self.assertEqual(validate_report(choice,records),findings)
        findings[0]["id"]="invented"
        choice["message"]["content"]=json.dumps({"findings":findings})
        with self.assertRaises(RuntimeError):
            validate_report(choice,records)
    def test_reject_truncation(self):
        with self.assertRaises(RuntimeError):
            validate_report({"finish_reason":"length","message":{}},[])
