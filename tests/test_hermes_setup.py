import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import hermes_setup as h
import runtime_manager as r

class HermesSetupTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.source=self.root/"source"
        self.dest=self.root/"dest"
        self.data=b"synthetic model data"
        self.digest="sha256:"+hashlib.sha256(self.data).hexdigest()
        self.blob=Path("blobs")/self.digest.replace(":","-")
        path=self.source/self.blob
        path.parent.mkdir(parents=True)
        path.write_bytes(self.data)
        self.manifest=h.manifest_path("qwen:test")
        target=self.source/self.manifest
        target.parent.mkdir(parents=True)
        target.write_text(json.dumps({"config":{"digest":self.digest,"size":len(self.data)},"layers":[]}))
        (self.source/"unrelated-secret").write_text("do not copy")

    def test_selected_model_only(self):
        h.copy_model(self.source,self.dest,"qwen:test")
        self.assertEqual((self.dest/self.blob).read_bytes(),self.data)
        self.assertTrue((self.dest/self.manifest).is_file())
        self.assertFalse((self.dest/"unrelated-secret").exists())
        h.copy_model(self.source,self.dest,"qwen:test")

    def test_digest_mismatch(self):
        (self.source/self.blob).write_bytes(b"x"*len(self.data))
        with self.assertRaises(ValueError):
            h.copy_model(self.source,self.dest,"qwen:test")
        self.assertFalse((self.dest/self.manifest).exists())

    def test_no_overwrite(self):
        h.copy_model(self.source,self.dest,"qwen:test")
        (self.dest/self.blob).write_bytes(b"x"*len(self.data))
        with self.assertRaises(ValueError):
            h.copy_model(self.source,self.dest,"qwen:test")

    def test_unsafe_ref(self):
        for ref in ("other/image@"+self.digest,"nousresearch/hermes-agent:latest"):
            with self.assertRaises(ValueError):
                h.approved_ref(ref,("nousresearch/hermes-agent",))

    def test_config_persistent(self):
        with patch.object(r,"STATE",self.root/"state"),patch.dict("os.environ",{},clear=True):
            r.save_runtime_config(self.digest,"qwen:test")
            self.assertEqual(r.configured_image("hermes"),self.digest)
            self.assertEqual(r.runner_model("hermes"),"qwen:test")
            self.assertEqual((r.STATE/"hermes-runtime.json").stat().st_mode & 0o777,0o600)
