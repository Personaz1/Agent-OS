import tempfile
import unittest
from pathlib import Path
import patch_review as p

class PatchReviewTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name)
        (self.root/"README.md").write_text("one\ntwo\nthree\n")
        (self.root/"SOUL.md").write_text("one\ntwo\nthree\n")

    def diff(self,path="README.md",hunk="@@ -1,3 +1,3 @@\n one\n-two\n+updated\n three\n"):
        return p.MARKER+"\ndiff -ruN /input/"+path+" /work/project/"+path+"\n--- /input/"+path+"\n+++ /work/project/"+path+"\n"+hunk

    def test_candidate_reconstruction(self):
        result=p.review(self.root,self.diff())
        self.assertEqual(result["status"],"candidate_validated")
        self.assertEqual(result["files"][0]["after_sha256"],p.sha("one\nupdated\nthree\n"))
        self.assertEqual((self.root/"README.md").read_text(),"one\ntwo\nthree\n")

    def test_reject_protected_paths(self):
        for path in ("SOUL.md","tests/test.py","docs/../README.md","agent_os.py","docs/.env.md"):
            with self.subTest(path=path),self.assertRaises(ValueError):
                p.review(self.root,self.diff(path))

    def test_reject_invalid_hunks(self):
        for hunk in ("@@ -1 +1 @@\n-other\n+updated\n","@@ -1,2 +1,2 @@\n one\n","@@ -1 +3 @@\n-one\n+updated\n"):
            with self.subTest(hunk=hunk),self.assertRaises(ValueError):
                p.review(self.root,self.diff(hunk=hunk))

    def test_reject_ambiguous_submission(self):
        with self.assertRaises(ValueError):
            p.review(self.root,self.diff()+self.diff())

    def test_reject_symlink(self):
        (self.root/"docs").mkdir()
        (self.root/"docs"/"link.md").symlink_to(self.root/"SOUL.md")
        with self.assertRaises(ValueError):
            p.review(self.root,self.diff("docs/link.md"))
