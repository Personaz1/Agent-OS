import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import orchestrator as q
import experience as e
import evolution

class ExperienceTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for p in (patch.object(q,"DB",Path(tmp.name)/"jobs.db"),patch.dict("os.environ",{"AGENT_OS_DEMO":"0"})):
            p.start()
            self.addCleanup(p.stop)

    def done(self,source="owner",provider="ollama"):
        job=q.enqueue("Example","test",source=source)
        q.claim()
        q.finish(job,provider,"result")
        return job

    def test_scoped_retrieval_and_revocation(self):
        job=self.done()
        e.record(q,job,"partial","USE_EXACT_UNITS")
        future={"id":job+1,"source":"owner","external":0,"engine":"analysis","project":"Example"}
        self.assertIn("USE_EXACT_UNITS",e.context(q,future))
        for overrides in ({"project":"Other"},{"external":1},{"source":"inbox:1"},{"engine":"hermes"}):
            self.assertEqual(e.context(q,{**future,**overrides}),"")
        self.assertEqual(e.context(q,{**future,"id":job}),"")
        self.assertTrue(e.revoke(q,job))
        self.assertEqual(e.context(q,future),"")

    def test_feedback_requires_valid_owner_result(self):
        for job in (self.done(source="inbox:1"),self.done(provider="demo")):
            with self.assertRaises(ValueError):
                e.record(q,job,"accepted")
        job=self.done()
        with self.assertRaises(ValueError):
            e.record(q,job,"rejected")
        e.record(q,job,"accepted")
        with self.assertRaises(ValueError):
            e.record(q,job,"accepted")

    def test_evolution_counts_without_lesson_text(self):
        e.record(q,self.done(),"rejected","PRIVATE_CORRECTION")
        evolution.schedule(manual=True)
        self.assertIn("'rejected': 1",q.jobs()[0]["prompt"])
        self.assertNotIn("PRIVATE_CORRECTION",q.jobs()[0]["prompt"])

    def test_real_worker_context_local_only(self):
        e.record(q,self.done(),"accepted","LOCAL_LESSON")
        q.enqueue("Example","next")
        with patch.object(q,"route_messages",return_value=("ollama","ok")) as route:
            q.work_once()
            self.assertIn("LOCAL_LESSON",str(route.call_args.args[0]))
            self.assertIsNone(route.call_args.args[1])
        q.enqueue("Example","public",external=True)
        with patch.object(q,"route_messages",return_value=("kilo","ok")) as route:
            q.work_once()
            self.assertNotIn("LOCAL_LESSON",str(route.call_args))
