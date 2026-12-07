import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import orchestrator as q
import experience as e
import procedural_memory as p
import skill_evaluation as v
import skill_statistics as s

def trial(i,task=None,expected="correct",baseline="wrong",assisted="correct",model="model-a",version=1):
    return {"job_id":i,"skill_id":1,"version":version,"model":model,
            "prompt":task or "Task "+str(i),"expected":expected,
            "output":json.dumps({"kind":"skill_evaluation","skill_id":1,"version":version,
                "model":model,"expected":expected,"delta":-999,
                "results":{"baseline":{"answer":baseline,"match":True},
                           "with_skill":{"answer":assisted,"match":False}}})}

class SkillStatisticsTests(unittest.TestCase):
    def test_exact_p_and_sample_gate(self):
        self.assertEqual(s.exact_p(0,0),1)
        self.assertEqual(s.exact_p(6,0),.03125)
        self.assertEqual(s.exact_p(3,3),1)
        self.assertEqual(s.summarize([trial(i) for i in range(6)])[0]["signal"],"insufficient_sample")
        result=s.summarize([trial(i) for i in range(10)])[0]
        self.assertEqual(result["signal"],"positive_signal")
        self.assertEqual(result["delta_pp"],100)
        self.assertEqual(result["wins"],10)
        self.assertEqual(result["with_skill_correct"],10)

    def test_negative_and_inconclusive(self):
        result=s.summarize([trial(i,baseline="correct",assisted="wrong") for i in range(10)])[0]
        self.assertEqual(result["signal"],"negative_signal")
        self.assertEqual(result["delta_pp"],-100)
        result=s.summarize([trial(i,baseline="correct",assisted="correct") for i in range(10)])[0]
        self.assertEqual(result["signal"],"inconclusive")
        self.assertEqual(result["ties"],10)

    def test_duplicate_and_conflicting_references(self):
        rows=[trial(1,"One task"),trial(2,"One  task",baseline="correct",assisted="wrong"),
              trial(3,"Other task"),trial(4,"Other task",expected="different")]
        result=s.summarize(rows)[0]
        self.assertEqual(result["tasks"],1)
        self.assertEqual(result["wins"],1)
        self.assertEqual(result["duplicates_ignored"],1)
        self.assertEqual(result["conflicting_tasks_excluded"],1)

    def test_model_version_isolation_and_malformed_output(self):
        rows=[trial(1),trial(2,model="model-b"),trial(3,version=2),
              {**trial(4),"output":"not JSON"},
              {**trial(5),"expected":"tampered"}]
        result=s.summarize(rows)
        self.assertEqual(len(result),3)
        self.assertEqual(sum(r["tasks"] for r in result),3)

    def test_report_excludes_revoked_versions(self):
        with tempfile.TemporaryDirectory() as root,patch.object(q,"DB",Path(root)/"jobs.db"),patch.dict("os.environ",{"AGENT_OS_DEMO":"0"}):
            source=q.enqueue("Example","source")
            q.claim()
            q.finish(source,"ollama","result")
            e.record(q,source,"accepted","PROCEDURE")
            skill=p.promote(q,source,"check")
            v.submit(q,skill["id"],1,"test question","correct")
            def route(messages,cloud,prefer,only):
                return "ollama","correct" if "PROCEDURE" in str(messages) else "wrong"
            with patch.object(q,"route_messages",side_effect=route):
                q.work_once()
            self.assertEqual(s.report(q)[0]["wins"],1)
            e.revoke(q,source)
            self.assertEqual(s.report(q),[])
