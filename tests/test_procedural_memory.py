import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import orchestrator as q
import experience as e
import procedural_memory as p

class ProceduralMemoryTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for mock in (patch.object(q,"DB",Path(tmp.name)/"jobs.db"),patch.dict("os.environ",{"AGENT_OS_DEMO":"0"})):
            mock.start()
            self.addCleanup(mock.stop)

    def reviewed(self,lesson,project="Example",verdict="accepted"):
        job=q.enqueue(project,"task")
        q.claim()
        q.finish(job,"ollama","result")
        e.record(q,job,verdict,lesson)
        return job

    def future(self,**changes):
        return {"id":999,"source":"owner","external":0,"engine":"analysis","project":"Example",**changes}

    def test_version_history_and_rollback(self):
        first=p.promote(q,self.reviewed("FIRST_PROCEDURE"),"verify")
        second=p.promote(q,self.reviewed("SECOND_PROCEDURE"),"verify")
        self.assertEqual(first["id"],second["id"])
        self.assertEqual(second["version"],2)
        self.assertIn("SECOND_PROCEDURE",p.context(q,self.future()))
        self.assertNotIn("FIRST_PROCEDURE",p.context(q,self.future()))
        p.activate(q,first["id"],1)
        self.assertIn("FIRST_PROCEDURE",p.context(q,self.future()))
        self.assertNotIn("SECOND_PROCEDURE",e.context(q,self.future()))
        self.assertEqual(len(p.library(q)[0]["versions"]),2)
        p.activate(q,first["id"],None)
        self.assertEqual(p.context(q,self.future()),"")
        self.assertEqual(e.context(q,self.future()),"")

    def test_revoked_evidence_invalidates_version(self):
        job=self.reviewed("REVOKED_PROCEDURE")
        skill=p.promote(q,job,"verify")
        e.revoke(q,job)
        self.assertEqual(p.context(q,self.future()),"")
        self.assertFalse(p.library(q)[0]["usable"])
        self.assertIsNone(p.library(q)[0]["versions"][0]["body"])
        with self.assertRaises(ValueError):
            p.activate(q,skill["id"],1)
        e.record(q,job,"accepted","NEW_PROCEDURE")
        self.assertEqual(p.context(q,self.future()),"")
        self.assertEqual(p.promote(q,job,"verify")["version"],2)

    def test_scope_and_explicit_review(self):
        job=self.reviewed("PRIVATE_PROCEDURE")
        p.promote(q,job,"verify")
        for override in ({"project":"Other"},{"external":1},{"source":"inbox:1"},{"engine":"hermes"},{"id":job}):
            self.assertEqual(p.context(q,self.future(**override)),"")
        with self.assertRaises(ValueError):
            p.promote(q,job,"verify")
        with self.assertRaises(ValueError):
            p.promote(q,job,"../bad")
        with self.assertRaises(ValueError):
            p.promote(q,self.reviewed(""),"empty")
        with patch.dict("os.environ",{"AGENT_OS_DEMO":"1"}):
            self.assertEqual(p.context(q,self.future()),"")
            with self.assertRaises(ValueError):
                p.promote(q,job,"another")

    def test_worker_uses_active_skill_locally_only(self):
        p.promote(q,self.reviewed("SKILL_CONTEXT"),"verify")
        q.enqueue("Example","next")
        with patch.object(q,"route_messages",return_value=("ollama","ok")) as route:
            q.work_once()
            self.assertIn("Owner-approved project skills",str(route.call_args.args[0]))
            self.assertIsNone(route.call_args.args[1])
        q.enqueue("Example","external",external=True)
        with patch.object(q,"route_messages",return_value=("kilo","ok")) as route:
            q.work_once()
            self.assertNotIn("SKILL_CONTEXT",str(route.call_args))
