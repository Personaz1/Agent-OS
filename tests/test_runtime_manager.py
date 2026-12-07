import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import runtime_manager as r

class RuntimeTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root=Path(tmp.name).resolve()
        (root/"snapshots"/"demo").mkdir(parents=True)
        (root/"models").mkdir()
        p=patch.object(r,"STATE",root)
        p.start()
        self.addCleanup(p.stop)
        p=patch.dict("os.environ",{"AGENT_OS_OPENCODE_IMAGE":"sha256:"+"a"*64})
        p.start()
        self.addCleanup(p.stop)

    def test_isolation(self):
        cmd=r.build_command("opencode","demo","test")
        self.assertIn("--read-only",cmd)
        self.assertEqual(cmd[cmd.index("--network")+1],"none")
        self.assertEqual(cmd[cmd.index("--pull")+1],"never")
        self.assertEqual(cmd[cmd.index("--cap-drop")+1],"ALL")
        self.assertEqual(sum("readonly" in x for x in cmd),2)
        self.assertNotIn("/var/run/docker.sock"," ".join(cmd))

    def test_path_escape(self):
        with self.assertRaises(ValueError):
            r.mounts("../demo")

    def test_symlink(self):
        (r.STATE/"snapshots"/"alias").symlink_to(r.STATE/"models",target_is_directory=True)
        with self.assertRaises(ValueError):
            r.mounts("alias")

    def test_unpinned(self):
        with patch.dict("os.environ",{"AGENT_OS_OPENCODE_IMAGE":"agent:latest"}):
            with self.assertRaises(RuntimeError):
                r.build_command("opencode","demo","test")

    def test_hermes_isolated(self):
        with patch.dict("os.environ",{"AGENT_OS_HERMES_IMAGE":"sha256:"+"b"*64}):
            cmd=r.build_command("hermes","demo","test")
            self.assertEqual(cmd[-1],"hermes")
            self.assertEqual(cmd[cmd.index("--network")+1],"none")
            self.assertEqual(cmd[cmd.index("--user")+1],"1000:1000")
            self.assertNotIn(".hermes"," ".join(cmd))

    def test_independent_smoke_readback(self):
        from subprocess import CompletedProcess
        expected=b"verified\n"
        with patch.object(r.subprocess,"run",return_value=CompletedProcess([],0,stdout=expected)) as run:
            r.verify_smoke_file("test-container",expected)
            self.assertEqual(run.call_args.args[0][:3],["docker","exec","test-container"])
        with patch.object(r.subprocess,"run",return_value=CompletedProcess([],0,stdout=b"wrong")):
            with self.assertRaises(RuntimeError):
                r.verify_smoke_file("test-container",expected)

    def test_unimplemented(self):
        with self.assertRaises(ValueError):
            r.build_command("goose","demo","test")

if __name__=="__main__":
    unittest.main()
